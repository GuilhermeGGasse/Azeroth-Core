from app.database.connection import test_connection

try:
    version = test_connection()
    print("Conexão estabelecida com sucesso!")
    print(version)

except Exception as error:
    print("Falha na conexão:")
    print(error)
