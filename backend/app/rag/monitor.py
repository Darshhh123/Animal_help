"""Background PDF scanner and watcher for the knowledge base."""

import asyncio
import logging
from pathlib import Path
from collections import defaultdict

from watchfiles import awatch

from .ingestion import ingest_directory, ingest_pdf

logger = logging.getLogger(__name__)
_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


async def scan_and_ingest(directory: Path) -> dict[str, int]:
    return await asyncio.to_thread(ingest_directory, directory)


async def watch_directory(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    async for changes in awatch(directory, debounce=500):
        changed = {Path(path) for _, path in changes if path.lower().endswith('.pdf')}
        for path in changed:
            if path.exists():
                try:
                    async with _locks[str(path).lower()]:
                        previous_size = -1
                        for _ in range(20):
                            current_size = path.stat().st_size
                            if current_size == previous_size and current_size > 0:
                                break
                            previous_size = current_size
                            await asyncio.sleep(0.25)
                        await asyncio.to_thread(ingest_pdf, path)
                    logger.info("Automatically processed %s", path.name)
                except Exception:
                    logger.exception("Automatic ingestion failed for %s", path.name)
            else:
                await scan_and_ingest(directory)
