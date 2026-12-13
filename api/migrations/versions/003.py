from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("ALTER TABLE accounts ADD COLUMN voice text NOT NULL DEFAULT 'padrao'")
    op.execute("""CREATE TABLE word_lists (
        id uuid PRIMARY KEY, owner uuid NOT NULL REFERENCES accounts(id), name text NOT NULL)""")
    op.execute("""CREATE TABLE list_words (
        list_id uuid REFERENCES word_lists(id) ON DELETE CASCADE,
        word_id bigint REFERENCES words(id), PRIMARY KEY(list_id, word_id))""")


def downgrade():
    raise RuntimeError("Reversão destrutiva exige um plano explícito.")

