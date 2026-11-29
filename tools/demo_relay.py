"""Local JSON and WebSocket service for the 1.8 SDK examples."""

import asyncio
import json
from http import HTTPStatus

from websockets.asyncio.server import ServerConnection, broadcast, serve


class DemoRoom:
    def __init__(self):
        self.players: dict[ServerConnection, str] = {}

    def announce(self):
        broadcast(self.players, json.dumps({
            "type": "players",
            "players": ", ".join(sorted(self.players.values())),
        }))

    async def handle(self, connection: ServerConnection):
        try:
            async for frame in connection:
                try:
                    message = json.loads(frame)
                except ValueError:
                    continue
                if not isinstance(message, dict):
                    continue
                if message.get("type") == "join":
                    name = message.get("player")
                    if (isinstance(name, str) and 0 < len(name) <= 50 and name.isprintable()
                            and (connection in self.players or len(self.players) < 8)):
                        self.players[connection] = name
                        self.announce()
                elif message.get("type") == "chat" and connection in self.players:
                    text = message.get("text")
                    if isinstance(text, str) and 0 < len(text) <= 500 and text.isprintable():
                        broadcast(self.players, json.dumps({
                            "type": "chat", "from": self.players[connection], "text": text,
                        }))
        finally:
            if self.players.pop(connection, None) is not None:
                self.announce()


def route(connection, request):
    if request.path == "/score":
        response = connection.respond(HTTPStatus.OK, '{"score": 81}')
        del response.headers["Content-Type"]
        response.headers["Content-Type"] = "application/json"
        return response
    if request.path != "/sala":
        return connection.respond(HTTPStatus.NOT_FOUND, "Not found")


async def main():
    room = DemoRoom()
    async with serve(room.handle, "127.0.0.1", 8765, process_request=route,
                     origins=[None], compression=None, max_size=4096, max_queue=8):
        print("Demonstração disponível em 127.0.0.1:8765", flush=True)
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
