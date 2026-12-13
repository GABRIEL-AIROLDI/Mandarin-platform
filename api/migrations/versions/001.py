from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for sql in [
        """CREATE TABLE accounts (id uuid PRIMARY KEY, email varchar(254) UNIQUE NOT NULL,
        password_hash text NOT NULL, level integer NOT NULL DEFAULT 0, recommendation uuid)""",
        """CREATE TABLE sessions (digest text PRIMARY KEY, owner uuid REFERENCES accounts(id),
        csrf text NOT NULL, idle bigint NOT NULL, expires bigint NOT NULL)""",
        "CREATE TABLE limits (key text PRIMARY KEY, hits integer NOT NULL, until_at bigint NOT NULL)",
        """CREATE TABLE attempts (id uuid PRIMARY KEY, owner uuid NOT NULL REFERENCES accounts(id),
        version text NOT NULL, level integer NOT NULL DEFAULT 1, result integer,
        created timestamptz NOT NULL DEFAULT now(), blocks jsonb NOT NULL DEFAULT '{}', draft jsonb NOT NULL DEFAULT '{}')""",
        """CREATE TABLE progress (owner uuid REFERENCES accounts(id), lesson text, done timestamptz
        NOT NULL DEFAULT now(), PRIMARY KEY(owner,lesson))""",
        """CREATE TABLE words (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, hanzi text NOT NULL,
        pinyin text NOT NULL, level integer NOT NULL, source text NOT NULL, version text NOT NULL,
        license text NOT NULL, definitions jsonb NOT NULL, UNIQUE(hanzi,pinyin,source,version))""",
    ]:
        op.execute(sql)


def downgrade():
    raise RuntimeError("Reversão destrutiva exige um plano explícito.")
