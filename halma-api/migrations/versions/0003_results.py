"""Who won"""

import sqlalchemy as sa
from alembic import op

from halma import Halma, parse

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("games", sa.Column("finished_at", sa.DateTime(), nullable=True))
    op.add_column("seats", sa.Column("won", sa.Boolean(), nullable=True))

    # Play the games from before again, to find out which are over and who won
    database = op.get_bind()
    settings = sa.text("SELECT id, size, players, teams, home_deadline, first FROM games")
    for id, *game in database.execute(settings).all():
        halma = Halma(*game)
        actions = sa.text('SELECT seat, start, "end" FROM actions WHERE game_id = :id ORDER BY number')
        for seat, start, end in database.execute(actions, {"id": id}).all():
            if start is None:
                halma.resign(seat)
            else:
                halma.move(parse(start), parse(end))
        if halma.result is None:
            continue
        database.execute(
            sa.text(
                "UPDATE games SET finished_at = (SELECT max(at) FROM actions WHERE game_id = :id) "
                "WHERE id = :id"
            ),
            {"id": id},
        )
        for seat in halma.seats:
            database.execute(
                sa.text("UPDATE seats SET won = :won WHERE game_id = :id AND seat = :seat"),
                {"id": id, "seat": seat, "won": seat in halma.result.winners},
            )


def downgrade() -> None:
    op.drop_column("seats", "won")
    op.drop_column("games", "finished_at")
