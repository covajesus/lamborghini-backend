<p align="center">
  <img src="../frontend/public/logo-lamborghini.svg" alt="Lamborghini Colección" width="220" />
</p>

<h1 align="center">Lamborghini Colección API</h1>

<p align="center">
  API de la tienda y del admin. FastAPI, MySQL InnoDB y correos desde
  <strong>info@lamborghinichile.cl</strong>.
</p>

<p align="center">
  <a href="https://api.lamborghinichile.cl/docs">Documentación</a>
  ·
  <a href="https://lamborghinichile.cl">Tienda</a>
  ·
  <a href="https://admin.lamborghinichile.cl">Admin</a>
</p>

## Qué hace

El servicio cubre catálogo, inventario, checkout con Klap y el ciclo del pedido. Cuando Klap confirma el pago, el cliente recibe un correo con el logo. Cada cambio de estado (En proceso, Confirmado, Enviado, Devuelto) también avisa por correo. Una devolución repone el inventario una sola vez.

Los estados no están escritos en el código de la pantalla: salen de la tabla `order_statuses`.

## Arquitectura

```text
app/api            rutas y dependencias
app/services       casos de uso
app/repositories   memoria y MySQL
app/domain         entidades
app/schemas        contratos HTTP
app/db             modelos SQLAlchemy y mappers
```

## Pedidos en MySQL

Motor **InnoDB**, claves primarias enteras autonuméricas y claves foráneas.

| Tabla | Clave | Relación |
| --- | --- | --- |
| `orders` | `order_id` | Cabecera del pedido |
| `order_statuses` | `order_status_id` | Catálogo de estados |
| `order_lines` | `order_line_id` | Una fila por producto |
| `checkout_sessions` | `checkout_session_id` | Pago pendiente, antes de existir el pedido |

`orders.order_status_id` apunta a `order_statuses`. `order_lines.order_id` y `checkout_sessions.order_id` apuntan a `orders`. Las líneas del pedido no viven en un JSON: cada producto es una fila.

| Código | Nombre | Se puede asignar a mano |
| --- | --- | --- |
| `pending` | Pendiente de pago | No |
| `paid` | Pagado | No. El pago lo confirma Klap |
| `simulated` | Pago simulado | No |
| `processing` | En proceso | Sí |
| `confirmed` | Confirmado | Sí |
| `shipped` | Enviado | Sí |
| `returned` | Devuelto | Sí. Devuelve stock |
| `rejected` | Rechazado | No |

## Arranque local

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 7776
```

La base local es MySQL `lb`, `utf8mb4`. La URL va en `.env` (`DATABASE_URL`, `PERSISTENCE=sql`). Ese archivo no se sube a git.

```bash
alembic upgrade head
pytest
```

Las pruebas usan memoria, no la base real.

Documentación local: http://127.0.0.1:7776/docs

## Producción

Servicio systemd `lb` en `/var/www/api.lamborghinichile.cl/public_html`.

```bash
sudo systemctl status lb
sudo systemctl restart lb
sudo journalctl -u lb -f
```

API pública: https://api.lamborghinichile.cl/docs

El `.env` del servidor es propio. No se copia el `.env` de Windows. Ahí viven la base, la clave de Klap y el SMTP de Google Workspace (`smtp.gmail.com`, puerto 587, cuenta `info@lamborghinichile.cl`).
