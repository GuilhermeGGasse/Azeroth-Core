from app.database.connection import test_connection as check_database_connection

try:
    version = check_database_connection()
    print("Conexão estabelecida com sucesso!")
    print(version)

except Exception as error:
    print("Falha na conexão:")
    print(error)