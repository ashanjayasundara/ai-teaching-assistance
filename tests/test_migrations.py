from chatbot.db.migrate import SCHEMA, load_migrations


def test_migrations_are_ordered_and_scoped_to_app_schema() -> None:
    migrations = load_migrations()

    versions = [version for version, _ in migrations]
    assert versions == sorted(versions)
    assert versions[0] == "001_init"

    sql = migrations[0][1]
    for table in ("users", "chat_sessions", "chat_messages", "token_usage"):
        assert f"CREATE TABLE {SCHEMA}.{table}" in sql
