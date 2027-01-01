"""One game on the Halma server."""

import httpx


class ApiError(Exception):
    """The server refused a request. The message is the server's explanation."""

    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code


class GameClient:
    """Creates a game, and holds its latest state and the tokens of the seats that joined here."""

    def __init__(self, http: httpx.Client, size: int, seats: int):
        self.http = http
        self.tokens: dict[int, str] = {}
        self.state = self._send("POST", "/api/games", {"size": size, "players": seats})
        self.url = f"/api/games/{self.state['id']}"

    def join(self, name: str) -> int:
        """Take the next open seat and return its number."""
        joined = self._send("POST", f"{self.url}/players", {"name": name})
        self.tokens[joined["seat"]] = joined["token"]
        self.state = joined["game"]
        return joined["seat"]

    def legal_moves(self) -> list[dict]:
        """Every move open to the seat whose turn it is."""
        return self._send("GET", f"{self.url}/legal-moves")

    def move(self, start: str, end: str) -> dict:
        """Play a move for the seat whose turn it is and return the move, with its path."""
        body = {"turn": self.state["turn"], "from": start, "to": end}
        self.state = self._send("POST", f"{self.url}/moves", body, seat=self.state["to_move"])
        return self.state["last_move"]

    def resign(self, seat: int) -> None:
        self.state = self._send("POST", f"{self.url}/resign", seat=seat)

    def _send(self, method: str, url: str, body: dict | None = None, seat: int | None = None):
        headers = {"Authorization": f"Bearer {self.tokens[seat]}"} if seat else {}
        response = self.http.request(method, url, json=body, headers=headers)
        if response.is_client_error:
            problem = response.json()
            raise ApiError(problem["code"], problem["detail"])
        return response.raise_for_status().json()
