from pgvector.django import VectorField

class PortableVectorField(VectorField):
    """Postgres dùng vector(n); SQLite lưu định dạng chuỗi pgvector để demo."""
    def db_type(self, connection):
        return "text" if connection.vendor == "sqlite" else super().db_type(connection)
