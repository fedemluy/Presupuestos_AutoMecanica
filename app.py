from datetime import datetime
import sqlite3
from flask import Flask, redirect, render_template, request, url_for

app = Flask(__name__)


def inicializar_bd():
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()

  # Tabla clientes (nombre obligatorio, apellido, teléfono y correo opcionales)
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            apellido TEXT,
            telefono TEXT,
            correo TEXT
        )
    """)

  # Tabla vehiculos (con campo activo para borrado lógico)
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS vehiculos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            matricula TEXT NOT NULL,
            marca TEXT NOT NULL,
            modelo TEXT NOT NULL,
            cliente_id INTEGER,
            activo INTEGER DEFAULT 1,
            FOREIGN KEY (cliente_id) REFERENCES clientes (id)
        )
    """)

  # Tabla presupuestos (con campo estado: activo, finalizado, cancelado)
  cursor.execute("""
    	CREATE TABLE IF NOT EXISTS presupuestos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
       	    vehiculo_id INTEGER,
            fecha TEXT,
            estado TEXT,
            observaciones TEXT,
            FOREIGN KEY (vehiculo_id) REFERENCES vehiculos (id)
    	  )
	""")

  # Tabla presupuesto_detalles
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS presupuesto_detalles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            presupuesto_id INTEGER,
            descripcion TEXT,
            total REAL,
            FOREIGN KEY (presupuesto_id) REFERENCES presupuestos (id) ON DELETE CASCADE
        )
    """)

  conn.commit()
  conn.close()


@app.route("/")
def index():
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()

  # Capturar filtros de búsqueda
  c_busqueda = request.args.get("c_q", "")
  v_busqueda = request.args.get("v_q", "")
  v_estado = request.args.get("v_estado", "")
  busqueda = request.args.get("q", "")
  p_estado = request.args.get("p_estado", "")

  # Consulta Clientes
  if c_busqueda:
    cursor.execute(
        """
            SELECT id, nombre, apellido, correo, telefono FROM clientes
            WHERE nombre LIKE ? OR apellido LIKE ? OR correo LIKE ?
        """,
        (f"%{c_busqueda}%", f"%{c_busqueda}%", f"%{c_busqueda}%"),
    )
  else:
    cursor.execute(
        "SELECT id, nombre, apellido, correo, telefono FROM clientes"
    )
  todos_clientes = cursor.fetchall()

  # Consulta Vehículos
  v_query = """
        SELECT v.id, v.matricula, v.marca, v.modelo, c.nombre, c.apellido, c.id, c.telefono, v.activo
        FROM vehiculos v
        JOIN clientes c ON v.cliente_id = c.id
        WHERE (v.matricula LIKE ? OR c.nombre LIKE ? OR c.apellido LIKE ?)
    """
  v_params = [f"%{v_busqueda}%", f"%{v_busqueda}%", f"%{v_busqueda}%"]

  if v_estado != "":
    v_query += " AND v.activo = ?"
    v_params.append(int(v_estado))

  cursor.execute(v_query, v_params)
  todos_vehiculos = cursor.fetchall()

  # Lista de vehículos para el desplegable de crear presupuesto
  cursor.execute("""
        SELECT v.id, v.matricula, v.marca, v.modelo, c.nombre, c.apellido
        FROM vehiculos v
        JOIN clientes c ON v.cliente_id = c.id
        WHERE v.activo = 1
    """)
  vehiculos = cursor.fetchall()

  # Consulta Presupuestos (Historial)
  p_query = """
        SELECT p.id, v.matricula, v.marca, v.modelo, c.nombre, c.apellido,
               (SELECT COALESCE(SUM(total), 0) FROM presupuesto_detalles WHERE presupuesto_id = p.id) as total_presupuesto,
               p.fecha, p.estado
        FROM presupuestos p
        JOIN vehiculos v ON p.vehiculo_id = v.id
        JOIN clientes c ON v.cliente_id = c.id
        WHERE (v.matricula LIKE ? OR c.nombre LIKE ? OR c.apellido LIKE ?)
    """
  p_params = [f"%{busqueda}%", f"%{busqueda}%", f"%{busqueda}%"]

  if p_estado:
    p_query += " AND p.estado = ?"
    p_params.append(p_estado)

  p_query += " ORDER BY p.id DESC"

  cursor.execute(p_query, p_params)
  presupuestos = cursor.fetchall()

  conn.close()
  return render_template(
      "index.html",
      todos_clientes=todos_clientes,
      todos_vehiculos=todos_vehiculos,
      vehiculos=vehiculos,
      presupuestos=presupuestos,
      c_busqueda=c_busqueda,
      v_busqueda=v_busqueda,
      v_estado=v_estado,
      busqueda=busqueda,
      p_estado=p_estado,
  )


@app.route("/nuevo-cliente", methods=["GET", "POST"])
def nuevo_cliente():
  if request.method == "POST":
    nombre = request.form["nombre"]
    apellido = request.form["apellido"]
    telefono = request.form["telefono"]
    correo = request.form["correo"]

    conn = sqlite3.connect("taller.db")
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO clientes (nombre, apellido, telefono, correo) VALUES (?, ?, ?, ?)",
        (nombre, apellido, telefono, correo),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("index"))
  return render_template("cliente.html", cliente=None, vehiculos_cliente=None)


@app.route("/editar-cliente/<int:id>", methods=["GET", "POST"])
def editar_cliente(id):
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()

  if request.method == "POST":
    nombre = request.form["nombre"]
    apellido = request.form["apellido"]
    telefono = request.form["telefono"]
    correo = request.form["correo"]
    cursor.execute(
        "UPDATE clientes SET nombre = ?, apellido = ?, telefono = ?, correo = ? WHERE id = ?",
        (nombre, apellido, telefono, correo, id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

  cursor.execute(
      "SELECT id, nombre, apellido, correo, telefono FROM clientes WHERE id = ?",
      (id,),
  )
  cliente = cursor.fetchone()

  cursor.execute(
      "SELECT id, matricula, marca, modelo, activo FROM vehiculos WHERE cliente_id = ?",
      (id,),
  )
  vehiculos_cliente = cursor.fetchall()

  conn.close()
  return render_template(
      "cliente.html", cliente=cliente, vehiculos_cliente=vehiculos_cliente
  )


@app.route("/nuevo-vehiculo", methods=["GET", "POST"], defaults={"cliente_id_preselected": None})
@app.route("/nuevo-vehiculo/<int:cliente_id_preselected>", methods=["GET", "POST"])
def nuevo_vehiculo(cliente_id_preselected):
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()

  if request.method == "POST":
    matricula = request.form["matricula"].upper().strip()
    marca = request.form["marca"]
    modelo = request.form["modelo"]
    cliente_id = request.form.get("cliente_id") or cliente_id_preselected

    cursor.execute(
        "INSERT INTO vehiculos (matricula, marca, modelo, cliente_id, activo) VALUES (?, ?, ?, ?, 1)",
        (matricula, marca, modelo, cliente_id),
    )
    conn.commit()
    conn.close()

    if cliente_id_preselected:
      return redirect(url_for("editar_cliente", id=cliente_id_preselected))
    return redirect(url_for("index"))

  cursor.execute("SELECT id, nombre, apellido FROM clientes ORDER BY nombre")
  clientes = cursor.fetchall()
  
  # Si viene preseleccionado, buscamos los datos de ese cliente para mostrarlos en el buscador
  cliente_pre_info = None
  if cliente_id_preselected:
    cursor.execute("SELECT id, nombre, apellido FROM clientes WHERE id = ?", (cliente_id_preselected,))
    cliente_pre_info = cursor.fetchone()

  conn.close()
  return render_template(
      "vehiculo.html", 
      vehiculo=None, 
      clientes=clientes, 
      cliente_fijo=cliente_id_preselected,
      cliente_pre_info=cliente_pre_info
  )

@app.route("/editar-vehiculo/<int:id>", methods=["GET", "POST"])
def editar_vehiculo(id):
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()

  if request.method == "POST":
    matricula = request.form["matricula"].upper().strip()
    marca = request.form["marca"]
    modelo = request.form["modelo"]
    cliente_id = request.form["cliente_id"]  # Aquí se recibe el nuevo cliente seleccionado
    activo = 1 if "activo" in request.form else 0

    cursor.execute(
        "UPDATE vehiculos SET matricula = ?, marca = ?, modelo = ?, cliente_id = ?, activo = ? WHERE id = ?",
        (matricula, marca, modelo, cliente_id, activo, id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

  cursor.execute(
      "SELECT id, matricula, marca, modelo, cliente_id, activo FROM vehiculos WHERE id = ?",
      (id,),
  )
  vehiculo = cursor.fetchone()

  cursor.execute("SELECT id, nombre, apellido FROM clientes ORDER BY nombre")
  clientes = cursor.fetchall()

  # Obtener info del cliente actual del vehículo para el buscador interactivo
  cliente_pre_info = None
  if vehiculo and vehiculo[4]:
    cursor.execute("SELECT id, nombre, apellido FROM clientes WHERE id = ?", (vehiculo[4],))
    cliente_pre_info = cursor.fetchone()

  conn.close()
  return render_template(
      "vehiculo.html", 
      vehiculo=vehiculo, 
      clientes=clientes, 
      cliente_fijo=None,
      cliente_pre_info=cliente_pre_info
  )


@app.route("/crear-presupuesto", methods=["POST"])
def crear_presupuesto():
  matricula_ingresada = request.form.get("vehiculo_id")
  if not matricula_ingresada:
    return redirect(url_for("index"))

  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()
  cursor.execute(
      "SELECT id FROM vehiculos WHERE matricula = ?",
      (matricula_ingresada.strip().upper(),),
  )
  res = cursor.fetchone()

  if not res:
    conn.close()
    return redirect(url_for("index"))

  vehiculo_id = res[0]
  fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M")

  cursor.execute(
      "INSERT INTO presupuestos (vehiculo_id, fecha, estado) VALUES (?, ?, 'activo')",
      (vehiculo_id, fecha_actual),
  )
  presupuesto_id = cursor.lastrowid
  conn.commit()
  conn.close()

  return redirect(url_for("editar_detalles_presupuesto", id=presupuesto_id))


@app.route("/cancelar-presupuesto/<int:id>")
def cancelar_presupuesto(id):
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()
  cursor.execute("UPDATE presupuestos SET estado = 'cancelado' WHERE id = ?", (id,))
  conn.commit()
  conn.close()
  return redirect(url_for("index"))

@app.route("/presupuesto/detalles/<int:id>", methods=["GET", "POST"])
def editar_detalles_presupuesto(id):
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()

  if request.method == "POST":
    accion = request.form.get("accion")
    observaciones = request.form.get("observaciones", "")

    # Actualizar las observaciones en cada POST para que no se pierdan los cambios al escribir
    cursor.execute(
        "UPDATE presupuestos SET observaciones = ? WHERE id = ?",
        (observaciones, id),
    )
    conn.commit()

    # Si se hizo clic en "Guardar y salir" y estaba cancelado o finalizado, pasa a 'activo'
    if accion == "guardar_salir":
      cursor.execute(
          "UPDATE presupuestos SET estado = 'activo' WHERE id = ? AND estado IN ('cancelado', 'finalizado')",
          (id,),
      )
      conn.commit()
      conn.close()
      return redirect(url_for("index"))

    # Si se hizo clic en "Finalizar e Imprimir", pasa a 'finalizado' (si no está cancelado)
    elif accion == "finalizar_imprimir":
      cursor.execute(
          "UPDATE presupuestos SET estado = 'finalizado' WHERE id = ? AND estado != 'cancelado'",
          (id,),
      )
      conn.commit()
      conn.close()
      return redirect(url_for("ver_presupuesto", id=id))

    # Si se agregó un nuevo ítem/detalle normal
    elif "descripcion" in request.form and request.form["descripcion"].strip():
      descripcion = request.form["descripcion"]
      total = float(request.form["total"])
      cursor.execute(
          "INSERT INTO presupuesto_detalles (presupuesto_id, descripcion, total) VALUES (?, ?, ?)",
          (id, descripcion, total),
      )
      conn.commit()

  cursor.execute(
      """
        SELECT v.matricula, v.marca, v.modelo, c.nombre, c.apellido, c.telefono, c.correo, p.fecha, p.id, p.estado, p.observaciones
        FROM presupuestos p
        JOIN vehiculos v ON p.vehiculo_id = v.id
        JOIN clientes c ON v.cliente_id = c.id
        WHERE p.id = ?
    """,
      (id,),
  )
  presupuesto = cursor.fetchone()

  cursor.execute(
      "SELECT id, descripcion, total FROM presupuesto_detalles WHERE presupuesto_id = ?",
      (id,),
  )
  detalles = cursor.fetchall()

  cursor.execute(
      "SELECT SUM(total) FROM presupuesto_detalles WHERE presupuesto_id = ?",
      (id,),
  )
  suma_res = cursor.fetchone()[0]
  suma_total = suma_res if suma_res else 0.0

  conn.close()
  return render_template(
      "detalles_presupuesto.html",
      presupuesto=presupuesto,
      detalles=detalles,
      suma_total=suma_total,
  )


@app.route("/eliminar-item/<int:item_id>/<int:presupuesto_id>")
def eliminar_item(item_id, presupuesto_id):
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()
  cursor.execute("DELETE FROM presupuesto_detalles WHERE id = ?", (item_id,))
  conn.commit()
  conn.close()
  return redirect(url_for("editar_detalles_presupuesto", id=presupuesto_id))


@app.route("/presupuesto/<int:id>")
def ver_presupuesto(id):
  conn = sqlite3.connect("taller.db")
  cursor = conn.cursor()

  # Al abrir/imprimir, cambia automáticamente a 'finalizado' si no está cancelado
  cursor.execute(
      "UPDATE presupuestos SET estado = 'finalizado' WHERE id = ? AND estado != 'cancelado'",
      (id,),
  )
  conn.commit()

  cursor.execute(
      """
        SELECT v.matricula, v.marca, v.modelo, c.nombre, c.apellido, c.telefono, c.correo, p.fecha, p.id
        FROM presupuestos p
        JOIN vehiculos v ON p.vehiculo_id = v.id
        JOIN clientes c ON v.cliente_id = c.id
        WHERE p.id = ?
    """,
      (id,),
  )
  presupuesto = cursor.fetchone()

  cursor.execute(
      "SELECT descripcion, total FROM presupuesto_detalles WHERE presupuesto_id = ?",
      (id,),
  )
  detalles = cursor.fetchall()

  cursor.execute(
      "SELECT SUM(total) FROM presupuesto_detalles WHERE presupuesto_id = ?",
      (id,),
  )
  suma_res = cursor.fetchone()[0]
  suma_total = suma_res if suma_res else 0.0

  conn.close()
  return render_template(
      "presupuesto.html", p=presupuesto, detalles=detalles, suma_total=suma_total
  )


if __name__ == "__main__":
  inicializar_bd()
  app.run(debug=False)
