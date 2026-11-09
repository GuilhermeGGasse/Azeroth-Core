from app.database.base import Base
from app.database import models

for table_name in Base.metadata.tables:
    print(table_name)

print(f"\nTotal de tabelas: {len(Base.metadata.tables)}")