import json
from pathlib import Path

from alembic import op
from sqlalchemy import text

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""CREATE TABLE editions (version text PRIMARY KEY, source text NOT NULL,
               review_state text NOT NULL, blocks jsonb NOT NULL, lessons jsonb NOT NULL)""")
    catalog = json.loads(Path("data/piloto-1.json").read_text(encoding="utf8"))
    op.get_bind().execute(
        text("""INSERT INTO editions VALUES ('piloto-1','Caderno de Mandarim',
                            'texto editorial piloto; áudio com aprovação individual',CAST(:blocks AS jsonb),CAST(:lessons AS jsonb))"""),
        {k: json.dumps(catalog[k]) for k in ("blocks", "lessons")},
    )
    op.execute(
        "ALTER TABLE attempts ADD FOREIGN KEY(version) REFERENCES editions(version)"
    )


def downgrade():
    raise RuntimeError("Reversão destrutiva exige um plano explícito.")
