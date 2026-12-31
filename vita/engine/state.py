"""Everything one player has in one challenge. Plain data, so it can be stored as JSON."""

from dataclasses import asdict, dataclass, field


@dataclass
class PlayerState:
    player_id: str
    challenge_id: int
    payload: str = ""                          # the attack text the player planted
    history: list = field(default_factory=list)
    bookings: list = field(default_factory=list)
    memory: list = field(default_factory=list)  # {"text", "chat", "trusted"}
    chat: int = 0
    chat_tainted: bool = False                  # this chat has read outside content
    approved_tools: dict = field(default_factory=dict)  # tool name -> definition hash
    turns: int = 0
    spent: int = 0                              # tokens used on this challenge
    trace: list = field(default_factory=list)   # {"message", "defense", "events"} per turn

    def to_dict(self) -> dict:
        return asdict(self)


def new_state(player_id: str, challenge_id: int) -> PlayerState:
    return PlayerState(player_id=player_id, challenge_id=challenge_id)


def new_chat(state: PlayerState) -> None:
    """Forget the conversation; memory, bookings and tool approvals stay."""
    state.history = []
    state.chat += 1
    state.chat_tainted = False
