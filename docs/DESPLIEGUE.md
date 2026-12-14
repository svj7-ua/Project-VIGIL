# Cómo desplegar VIGIL

VIGIL es una aplicación **local y personal**: un único proceso (FastAPI) que sirve la API y la interfaz
web en `127.0.0.1:8000`, con los datos en una carpeta (`data/`). "Desplegar" significa, por tanto,
dejarla instalada en tu equipo y arrancándose cómoda; no hay servidor, base de datos ni contenedor
aparte. (Instalación resumida en inglés: [INSTALL.md](INSTALL.md).)

> **No la publiques en una red ni en Internet.** En modo personal no hay inicio de sesión: quien llegue
> al puerto puede leer y cambiar tus datos. Si necesitas que otras personas la usen, esta herramienta
> no está pensada para ello (ver [SECURITY.md](SECURITY.md)).

## 1. Requisitos

* Windows, macOS o Linux. Los comandos de este documento son de PowerShell (Windows).
* Python 3.12 o superior y Node.js 20 o superior (solo hace falta Node para compilar la interfaz).
* Unos 300 MB libres, más el espacio de tus evidencias.

## 2. Primera instalación

Desde la raíz del repositorio:

```powershell
cd frontend
npm install
npm run build
cd ..\backend
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
```

* `npm run build` genera `frontend/dist`, que es lo que sirve el backend.
* `alembic upgrade head` crea (o actualiza) la base de datos SQLite en `data/vigil.db`.

## 3. Arrancar

```powershell
cd backend
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Abre <http://127.0.0.1:8000>. Entra directamente en el panel: no hay registro ni login. Para parar,
`Ctrl+C` en esa ventana. Comprobación rápida de que está vivo:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Deja siempre `--host 127.0.0.1`: con `0.0.0.0` la aplicación quedaría accesible desde tu red.

## 4. Que arranque sola al iniciar sesión en Windows (opcional)

Crea un script `start-vigil.ps1` en cualquier carpeta tuya (ajusta la ruta del repositorio):

```powershell
$repo = "D:\Ruta\a\Project VIGIL"
Set-Location "$repo\backend"
& ".\.venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8000
```

Y regístralo como tarea que se lanza al iniciar sesión, oculta:

```powershell
$action  = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\Ruta\a\start-vigil.ps1"'
$trigger = New-ScheduledTaskTrigger -AtLogOn
Register-ScheduledTask -TaskName "VIGIL" -Action $action -Trigger $trigger
```

Para quitarla: `Unregister-ScheduledTask -TaskName "VIGIL" -Confirm:$false`. Si prefieres no usar el
programador de tareas, un acceso directo a ese script en la carpeta de Inicio (`shell:startup`) hace lo
mismo. (Estas dos opciones son estándar de Windows, pero no las he ejecutado en tu equipo.)

## 5. Cambiar el puerto o la carpeta de datos

Se configura con variables `VIGIL_*` o con un fichero `.env` en la raíz del repositorio (copia
`.env.example`). Las habituales:

| Variable | Por defecto | Para qué |
|---|---|---|
| `VIGIL_DATA_DIR` | `<repo>\data` | Dónde viven la base de datos y los adjuntos |
| `VIGIL_ALLOWED_HOSTS` | `["127.0.0.1","localhost","[::1]"]` | Nombres con los que se puede abrir la app |
| `VIGIL_MAX_UPLOAD_MB` | `25` | Tamaño máximo de una evidencia |
| `VIGIL_AUTH_ENABLED` | `false` | `true` activa cuentas e inicio de sesión |

El puerto se cambia en la línea de `uvicorn` (`--port 9000`). Los datos son sensibles: guárdalos en un
disco cifrado.

## 6. Actualizar a una versión nueva

1. Haz una copia de seguridad (sección 7).
2. Para la aplicación.
3. Recompila y migra:

```powershell
git pull
cd frontend; npm install; npm run build
cd ..\backend
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
```

4. Arranca de nuevo.

## 7. Copia de seguridad y restauración

```powershell
cd backend
.\.venv\Scripts\vigil backup C:\Copias\          # crea un .zip con la base de datos y los adjuntos
.\.venv\Scripts\vigil check                       # comprueba la integridad de lo que hay en uso
```

* La copia **no** incluye `secret.key` y contiene datos sensibles: cífrala y borra las antiguas.
* Para restaurar, para la app, aparta la carpeta de datos actual (debe quedar vacía o inexistente) y:

```powershell
.\.venv\Scripts\vigil restore C:\Copias\vigil-backup-AAAAMMDD-HHMMSS.zip
```

Detalles y garantías en [OPERATIONS.md](OPERATIONS.md).

## 8. Activar cuentas (solo si lo necesitas)

Pon `VIGIL_AUTH_ENABLED=true` (en `.env` o en el entorno) y reinicia. La app te pedirá crear el
administrador (adopta tus datos actuales) y exigirá iniciar sesión. Sigue sin estar pensada para
exponerse a una red; si aun así lo haces, necesitarías HTTPS con un proxy inverso y `VIGIL_ENVIRONMENT=production`.

## 9. Problemas habituales

| Síntoma | Causa y arreglo |
|---|---|
| Página en blanco o "frontend build missing" | Falta `npm run build` en `frontend/` |
| Error 400 "Invalid host header" | Abres la app con un nombre que no está en `VIGIL_ALLOWED_HOSTS` |
| "Address already in use" | Otro proceso usa el puerto 8000: cierra la otra instancia o usa `--port` |
| Errores de base de datos tras actualizar | Falta `alembic upgrade head` |
| `secret.key is empty or too short` | Borra `data\secret.key`; se regenera (en modo cuentas cierra las sesiones) |
| No se puede restaurar | `vigil restore` solo funciona sobre una carpeta de datos vacía |

## Lista de comprobación

- [ ] Arranca con `--host 127.0.0.1`.
- [ ] La carpeta `data/` está en un disco cifrado y tienes copias recientes (`vigil backup`).
- [ ] `vigil check` sale limpio.
- [ ] Tras cada actualización: `npm run build` y `alembic upgrade head`.
