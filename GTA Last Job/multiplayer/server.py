import asyncio

MAX_CONNECTIONS = 200

class Player:
    def __init__(self, addr, writer, id=-1):
        self.addr = addr
        self.writer = writer
        self.id = id
        self.nickname = ""
        self.hp = None
        self.armour = None
        self.x = None
        self.y = None
        if self.id != -1:
            players[id] = self


async def send(player: Player, data: str):
    print(f"SENDING {data}")
    if not data.endswith("\n"):
        data = data + "\n"
    if isinstance(data, str):
        data = data.encode()
    player.writer.write(data)
    asyncio.create_task(player.writer.drain())
    print(f"sent '{data}' to player.id={player.id}")

async def sendall(data: str):
    print(f"SENDING {data} TO ALL")
    if not data.endswith("\n"):
        data = data + "\n"
    if isinstance(data, str):
        data = data.encode()
    for player in players.values():
        player.writer.write(data)
        asyncio.create_task(player.writer.drain())

async def disconnect(player: Player, reason: str=""):
    for other in players.values():
        if other == player:
            await send(other, f"discon;{reason}")
        await send(other, f"quit;{player.id};{reason}")
    player.writer.close()
    await player.writer.wait_closed()
    players.remove(player)

async def handle_pos(args, player):
    await sendall(f"pos;{player.id};{int(args[0])};{int(args[1])}")

async def handle_r(args, player):
    await sendall(f"r;{player.id};{int(args[0])}")

async def handle_msg(args, player):
    await sendall(f"msg;{player.id};{args[1]}")


async def handle_join(args, player):
    nickname = args[0]
    hp = args[1]
    armour = args[2]
    x = args[3]
    y = args[4]
    if any([getattr(p, "nickname") == nickname for p in players.values()]):
        await send(player, "discon;Nickname already in use")
        return False
    id = get_next_free_id()
    if id == -1:
        await send(player, "discon;No free slots left")
        return False

    player.id = id
    player.nickname = nickname
    player.hp = hp
    player.armour = armour
    player.x = x
    player.y = y
    await send(player, f"con;{id}")
    players[id] = player

    for p in players.values():
        # create other players for that new player
        await send(player, f"new_p;{p.id};{p.nickname};{p.hp};{p.armour};{p.x};{p.y}")

    await sendall(f"new_p;{id};{nickname};{hp};{armour};{x};{y}")
        

players: dict[int, Player] = {}

handlers: dict[str, callable] = {
    "pos": handle_pos,
    "r": handle_r,
    "msg": handle_msg,
    "join": handle_join
}


def get_next_free_id():
    ids = [p.id for p in players.values()]
    for i in range(MAX_CONNECTIONS):
        if i not in ids:
            return i
    return -1

async def handle(data: str, player: Player):
    print(f"GOT {data}")
    args = data.split(";") or []
    handler = handlers.get(args[0])
    if handler:
        try:
            await handler(args[1:], player)
            # await send(player, "ok")
        except Exception as e:
            print(f"Error while handling '{data}': {e}")
            await send(player, "err")
    else:
        print(f"no handler found for '{data}'")
        # await send(player, "no-handler")


async def handle_connect(reader, writer):
    addr = writer.get_extra_info("peername") # example: (("123.45.56.7", 1337))
    print(f"New connection from: {addr}")

    player = Player(addr, writer)

    while True:
        bytes_data = await reader.readline()
        data = bytes_data.decode().strip()
        await handle(data, player)

async def main():
    server = await asyncio.start_server(handle_connect, "0.0.0.0", 1997)

    print("STARTUP SUCCESSFULL", server.__dict__)

    async with server:
        await server.serve_forever()

asyncio.run(main())