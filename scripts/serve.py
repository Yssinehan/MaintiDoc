"""Run a local ASGI process with a Windows event loop supported by Psycopg."""
import asyncio

from uvicorn.main import main


def selector_loop() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop()

if __name__ == "__main__":
    main()
