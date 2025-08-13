# CH Postal - CRUD (Violet Evergarden)

Aplicación CRUD en **Flask + SQLite** para gestionar **Auto Memory Dolls**, **Clientes** y **Cartas**, con lógica de negocio solicitada.

## Requisitos del reto (resumen)
- CRUD de Dolls, Clientes y Cartas.
- Asignación automática de Doll activa con **< 5 cartas en proceso** (borrador o revisado).
- Flujo de estados de la carta: **borrador → revisado → enviado**. Solo borrar en borrador.
- Búsqueda por cliente o ciudad (en listados).
- Validaciones básicas: **sin campos vacíos** y **máximo 5 cartas en proceso por Doll**.
- Reporte por Doll: total de cartas y cantidad de clientes distintos.
- UI con Bootstrap (responsive).
- Base de datos real (SQLite). **Sin Excel ni memoria**.
- Bonus: Endpoints JSON `/api/dolls`, `/api/clients`, `/api/letters`.

## Cómo correr (rápido) — VS Code
1. Abre VS Code y **File > Open Folder**: selecciona esta carpeta.
2. Abre una terminal en VS Code:
   ```bash
   python -m venv .venv
   # Windows PowerShell
   .venv\Scripts\Activate.ps1
   # macOS/Linux
   # source .venv/bin/activate

   pip install flask flask_sqlalchemy
   ```
3. Inicializa la BD (una vez):
   ```bash
   flask --app app.py initdb
   flask --app app.py seed   # (opcional) datos de ejemplo
   ```
4. Ejecuta:
   ```bash
   python app.py
   # Abre http://127.0.0.1:5000
   ```

## Estructura
```
violet_crud/
├─ app.py
├─ templates/
│  ├─ base.html
│  ├─ index.html
│  ├─ dolls_list.html
│  ├─ doll_form.html
│  ├─ clients_list.html
│  ├─ client_form.html
│  ├─ letters_list.html
│  ├─ letter_form.html
│  └─ letter_detail.html
└─ static/
   └─ style.css
```

## Notas para la presentación
- Muestra la creación de un **cliente** y una **Doll**.
- Crea una **carta** en *borrador* con asignación **Auto** (explica la regla de `<5` en proceso).
- Avanza estados hasta **enviado** y enseña que **ya no se puede eliminar**.
- Intenta eliminar una carta en **revisado** para mostrar que **no se permite**.
- Busca por ciudad/nombre y enseña el **reporte** de Dolls.
- Abre `/api/dolls` para evidenciar la API (bonus).
