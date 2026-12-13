from api.db import engine, run


def grant():
    with engine.begin() as c:
        for sql in (
            "GRANT SELECT,INSERT,UPDATE ON accounts,attempts TO mandarim_app",
            "GRANT SELECT,INSERT,UPDATE,DELETE ON sessions,limits TO mandarim_app",
            "GRANT SELECT,INSERT ON progress TO mandarim_app",
            "GRANT SELECT,INSERT,UPDATE ON word_lists TO mandarim_app",
            "GRANT SELECT,INSERT,DELETE ON list_words TO mandarim_app",
            "GRANT SELECT ON words,editions TO mandarim_app",
        ):
            run(c, sql)


if __name__ == "__main__":
    grant()
