# MySQL con PyMySQL (no hay que compilar nada, sirve en Windows y en cPanel).
# Si está instalado mysqlclient, Django usa ese y esto no hace nada.
try:
    import MySQLdb  # noqa: F401
except ImportError:
    try:
        import pymysql
    except ImportError:
        pass
    else:
        pymysql.version_info = (2, 2, 1, 'final', 0)  # Django pide mysqlclient 2.2.1 o más nuevo
        pymysql.install_as_MySQLdb()
