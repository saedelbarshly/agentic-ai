from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Parent class for every ORM model.

    Each model that inherits from Base registers its table in Base.metadata.
    Alembic reads Base.metadata to know what the tables should look like.
    """
    pass