import os
from functools import wraps

from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
import psutil
import time

app = Flask(__name__)

# Set SECRET_KEY in your hosting provider's environment variables.
# The fallback is only for local development.
app.secret_key = os.environ.get("SECRET_KEY", "servereye-local-development-key")


def get_db_connection():
    """Create a MySQL connection using environment-based configuration."""
    return mysql.connector.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "servereye_db"),
        port=int(os.environ.get("DB_PORT", "3306")),
        connection_timeout=10
    )


def login_required(view_function):
    """Redirect visitors to login unless they have an authenticated session."""
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/")
        return view_function(*args, **kwargs)
    return wrapped_view


# ==================================================
# RECOMMENDATION FUNCTION
# ==================================================

def get_recommendation(resource, usage):

    if resource == "CPU":

        critical = 85
        warning = 70

        if usage >= critical:
            return (
                "Critical",
                "CPU usage is very high.",
                "Close unnecessary applications and check which processes are using high CPU."
            )

        elif usage >= warning:
            return (
                "Warning",
                "CPU usage is high.",
                "Monitor CPU usage and close unnecessary applications if high usage continues."
            )

        else:
            return (
                "Healthy",
                "CPU usage is within normal range.",
                "No action required. Continue monitoring the CPU."
            )

    elif resource == "RAM":

        critical = 85
        warning = 70

        if usage >= critical:
            return (
                "Critical",
                "Memory usage is very high.",
                "Close unnecessary applications and free available RAM."
            )

        elif usage >= warning:
            return (
                "Warning",
                "Memory usage is high.",
                "Monitor RAM usage and close applications that are not required."
            )

        else:
            return (
                "Healthy",
                "Memory usage is within normal range.",
                "No action required. Continue monitoring RAM."
            )

    elif resource == "DISK":

        critical = 90
        warning = 75

        if usage >= critical:
            return (
                "Critical",
                "Disk storage is almost full.",
                "Delete unnecessary files and move large files to another storage location."
            )

        elif usage >= warning:
            return (
                "Warning",
                "Disk storage usage is high.",
                "Review large and unnecessary files and free some storage space."
            )

        else:
            return (
                "Healthy",
                "Disk storage is within normal range.",
                "No action required. Continue monitoring storage."
            )

    return (
        "Healthy",
        "System is operating normally.",
        "No action required."
    )


# ==================================================
# LOGIN PAGE
# ==================================================

@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        if "user_id" in session:
            return redirect("/dashboard")
        return render_template("login.html", message=None)

    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    if not username or not password:
        return render_template(
            "login.html",
            message="Enter both username and password."
        )

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, username, password
            FROM users
            WHERE username = %s
            """,
            (username,)
        )
        user = cursor.fetchone()

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

    if user and check_password_hash(user[2], password):
        session.clear()
        session["user_id"] = user[0]
        session["username"] = user[1]
        return redirect("/dashboard")

    return render_template(
        "login.html",
        message="Incorrect username or password."
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ==================================================
# DASHBOARD
# ==================================================

@app.route("/dashboard")
@login_required
def dashboard():

    # ------------------------------
    # CPU
    # ------------------------------

    cpu_usage = psutil.cpu_percent(interval=1)

    cpu_status, cpu_message, cpu_action = get_recommendation(
        "CPU",
        cpu_usage
    )

    # ------------------------------
    # MEMORY / RAM
    # ------------------------------

    memory_info = psutil.virtual_memory()

    memory_usage = memory_info.percent

    total_memory = round(
        memory_info.total / (1024 ** 3),
        2
    )

    used_memory = round(
        memory_info.used / (1024 ** 3),
        2
    )

    available_memory = round(
        memory_info.available / (1024 ** 3),
        2
    )

    memory_status, memory_message, memory_action = get_recommendation(
        "RAM",
        memory_usage
    )

    # ------------------------------
    # DISK
    # ------------------------------

    disk_info = psutil.disk_usage("/")

    disk_usage = disk_info.percent

    total_disk = round(
        disk_info.total / (1024 ** 3),
        2
    )

    used_disk = round(
        disk_info.used / (1024 ** 3),
        2
    )

    free_disk = round(
        disk_info.free / (1024 ** 3),
        2
    )

    disk_status, disk_message, disk_action = get_recommendation(
        "DISK",
        disk_usage
    )

    # ------------------------------
    # NETWORK
    # ------------------------------

    network_info = psutil.net_io_counters()

    bytes_sent = round(
        network_info.bytes_sent / (1024 ** 2),
        2
    )

    bytes_received = round(
        network_info.bytes_recv / (1024 ** 2),
        2
    )

    # ------------------------------
    # SYSTEM UPTIME
    # ------------------------------

    boot_time = psutil.boot_time()

    uptime_seconds = time.time() - boot_time

    days = int(uptime_seconds // 86400)

    hours = int(
        (uptime_seconds % 86400) // 3600
    )

    minutes = int(
        (uptime_seconds % 3600) // 60
    )

    uptime = f"{days}d {hours}h {minutes}m"

    # ------------------------------
    # OVERALL SERVER HEALTH
    # ------------------------------

    statuses = [
        cpu_status,
        memory_status,
        disk_status
    ]

    if "Critical" in statuses:

        server_health = "Critical"
        health_score = 0

    elif "Warning" in statuses:

        server_health = "Warning"
        health_score = 70

    else:

        server_health = "Healthy"
        health_score = 100

    # ------------------------------
    # SEND DATA TO DASHBOARD
    # ------------------------------

    return render_template(
        "dashboard.html",

        cpu_usage=cpu_usage,

        memory_usage=memory_usage,
        total_memory=total_memory,
        used_memory=used_memory,
        available_memory=available_memory,

        disk_usage=disk_usage,
        total_disk=total_disk,
        used_disk=used_disk,
        free_disk=free_disk,

        bytes_sent=bytes_sent,
        bytes_received=bytes_received,

        uptime=uptime,

        cpu_status=cpu_status,
        cpu_message=cpu_message,
        cpu_action=cpu_action,

        memory_status=memory_status,
        memory_message=memory_message,
        memory_action=memory_action,

        disk_status=disk_status,
        disk_message=disk_message,
        disk_action=disk_action,

        server_health=server_health,
        health_score=health_score
    )


# ==================================================
# CPU MONITORING PAGE
# ==================================================

@app.route("/cpu")
@login_required
def cpu():

    # CPU USAGE
    cpu_usage = psutil.cpu_percent(interval=1)

    # CPU CORES
    physical_cores = psutil.cpu_count(
        logical=False
    )

    logical_cores = psutil.cpu_count(
        logical=True
    )

    # CPU FREQUENCY
    cpu_frequency = psutil.cpu_freq()

    if cpu_frequency:

        current_frequency = round(
            cpu_frequency.current,
            2
        )

        max_frequency = round(
            cpu_frequency.max,
            2
        )

    else:

        current_frequency = 0
        max_frequency = 0

    # INDIVIDUAL CORE USAGE
    core_usage = psutil.cpu_percent(
        interval=1,
        percpu=True
    )

    # RECOMMENDATION
    cpu_status, cpu_message, cpu_action = get_recommendation(
        "CPU",
        cpu_usage
    )

    return render_template(
        "cpu.html",

        cpu_usage=cpu_usage,

        physical_cores=physical_cores,
        logical_cores=logical_cores,

        current_frequency=current_frequency,
        max_frequency=max_frequency,

        core_usage=core_usage,

        cpu_status=cpu_status,
        cpu_message=cpu_message,
        cpu_action=cpu_action
    )


# ==================================================
# MEMORY MONITORING PAGE
# ==================================================

@app.route("/memory")
@login_required
def memory():

    memory_info = psutil.virtual_memory()

    memory_usage = memory_info.percent

    total_memory = round(
        memory_info.total / (1024 ** 3),
        2
    )

    used_memory = round(
        memory_info.used / (1024 ** 3),
        2
    )

    available_memory = round(
        memory_info.available / (1024 ** 3),
        2
    )

    free_memory = round(
        memory_info.free / (1024 ** 3),
        2
    )

    # RECOMMENDATION
    memory_status, memory_message, memory_action = get_recommendation(
        "RAM",
        memory_usage
    )

    return render_template(
        "memory.html",

        memory_usage=memory_usage,

        total_memory=total_memory,
        used_memory=used_memory,
        available_memory=available_memory,
        free_memory=free_memory,

        memory_status=memory_status,
        memory_message=memory_message,
        memory_action=memory_action
    )


# ==================================================
# DISK MONITORING PAGE
# ==================================================

@app.route("/disk")
@login_required
def disk():

    disk_info = psutil.disk_usage("/")

    disk_usage = disk_info.percent

    total_disk = round(
        disk_info.total / (1024 ** 3),
        2
    )

    used_disk = round(
        disk_info.used / (1024 ** 3),
        2
    )

    free_disk = round(
        disk_info.free / (1024 ** 3),
        2
    )

    # RECOMMENDATION
    disk_status, disk_message, disk_action = get_recommendation(
        "DISK",
        disk_usage
    )

    return render_template(
        "disk.html",

        disk_usage=disk_usage,

        total_disk=total_disk,
        used_disk=used_disk,
        free_disk=free_disk,

        disk_status=disk_status,
        disk_message=disk_message,
        disk_action=disk_action
    )


# ==================================================
# NETWORK MONITORING PAGE
# ==================================================

@app.route("/network")
@login_required
def network():

    network_info = psutil.net_io_counters()

    bytes_sent = round(
        network_info.bytes_sent / (1024 ** 2),
        2
    )

    bytes_received = round(
        network_info.bytes_recv / (1024 ** 2),
        2
    )

    return render_template(
        "network.html",

        bytes_sent=bytes_sent,
        bytes_received=bytes_received
    )


# ==================================================
# REGISTRATION PAGE
# ==================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "GET":
        return render_template(
            "register.html",
            message=None
        )

    # ------------------------------
    # GET FORM DATA
    # ------------------------------

    full_name = request.form.get(
        "full_name"
    )

    username = request.form.get(
        "username"
    )

    email = request.form.get(
        "email"
    )

    password = request.form.get(
        "password"
    )

    confirm_password = request.form.get(
        "confirm_password"
    )

    # ------------------------------
    # CHECK FORM AND PASSWORD
    # ------------------------------

    if not all([full_name, username, email, password, confirm_password]):
        return render_template(
            "register.html",
            message="Please fill in all fields."
        )

    if password != confirm_password:
        return render_template(
            "register.html",
            message="Passwords do not match."
        )

    if len(password) < 8:
        return render_template(
            "register.html",
            message="Password must contain at least 8 characters."
        )

    # ------------------------------
    # CONNECT DATABASE
    # ------------------------------

    conn = get_db_connection()
    cursor = conn.cursor()

    # ------------------------------
    # CHECK USERNAME AND EMAIL
    # ------------------------------

    cursor.execute(
        """
        SELECT id
        FROM users
        WHERE username = %s OR email = %s
        """,
        (username, email)
    )

    existing_user = cursor.fetchone()

    if existing_user:
        cursor.close()
        conn.close()
        return render_template(
            "register.html",
            message="Username or email already exists."
        )

    # ------------------------------
    # INSERT USER WITH HASHED PASSWORD
    # ------------------------------

    cursor.execute(
        """
        INSERT INTO users
        (full_name, username, email, password)
        VALUES (%s, %s, %s, %s)
        """,
        (
            full_name,
            username,
            email,
            generate_password_hash(password)
        )
    )

    conn.commit()

    # ------------------------------
    # CLOSE DATABASE
    # ------------------------------

    cursor.close()
    conn.close()

    # ------------------------------
    # GO TO LOGIN
    # ------------------------------

    return redirect("/")


# ==================================================
# CPU TROUBLESHOOTING
# ==================================================

@app.route("/troubleshooting/cpu")
@login_required
def cpu_troubleshooting():

    cpu_usage = psutil.cpu_percent(
        interval=1
    )

    cpu_status, cpu_message, cpu_action = get_recommendation(
        "CPU",
        cpu_usage
    )

    return render_template(
        "cpu_troubleshooting.html",

        cpu_usage=cpu_usage,

        cpu_status=cpu_status,
        cpu_message=cpu_message,
        cpu_action=cpu_action
    )


# ==================================================
# MEMORY TROUBLESHOOTING
# ==================================================

@app.route("/troubleshooting/memory")
@login_required
def memory_troubleshooting():

    memory_info = psutil.virtual_memory()

    memory_usage = memory_info.percent

    total_memory = round(
        memory_info.total / (1024 ** 3),
        2
    )

    used_memory = round(
        memory_info.used / (1024 ** 3),
        2
    )

    available_memory = round(
        memory_info.available / (1024 ** 3),
        2
    )

    memory_status, memory_message, memory_action = get_recommendation(
        "RAM",
        memory_usage
    )

    return render_template(
        "memory_troubleshooting.html",

        memory_usage=memory_usage,

        total_memory=total_memory,
        used_memory=used_memory,
        available_memory=available_memory,

        memory_status=memory_status,
        memory_message=memory_message,
        memory_action=memory_action
    )


# ==================================================
# DISK TROUBLESHOOTING
# ==================================================

@app.route("/troubleshooting/disk")
@login_required
def disk_troubleshooting():

    disk_info = psutil.disk_usage("/")

    disk_usage = disk_info.percent

    total_disk = round(
        disk_info.total / (1024 ** 3),
        2
    )

    used_disk = round(
        disk_info.used / (1024 ** 3),
        2
    )

    free_disk = round(
        disk_info.free / (1024 ** 3),
        2
    )

    disk_status, disk_message, disk_action = get_recommendation(
        "DISK",
        disk_usage
    )

    return render_template(
        "disk_troubleshooting.html",

        disk_usage=disk_usage,

        total_disk=total_disk,
        used_disk=used_disk,
        free_disk=free_disk,

        disk_status=disk_status,
        disk_message=disk_message,
        disk_action=disk_action
    )


# ==================================================
# ALERTS
# ==================================================

@app.route("/alerts")
@login_required
def alerts():

    alerts = []

    # ------------------------------
    # CPU ALERT
    # ------------------------------

    cpu_usage = psutil.cpu_percent(
        interval=1
    )

    cpu_status, cpu_message, cpu_action = get_recommendation(
        "CPU",
        cpu_usage
    )

    if cpu_status != "Healthy":

        alerts.append({
            "alert_type": "CPU",
            "severity": cpu_status,
            "message": cpu_message,
            "action": cpu_action,
            "created_at": time.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        })

    # ------------------------------
    # MEMORY ALERT
    # ------------------------------

    memory_info = psutil.virtual_memory()

    memory_usage = memory_info.percent

    memory_status, memory_message, memory_action = get_recommendation(
        "RAM",
        memory_usage
    )

    if memory_status != "Healthy":

        alerts.append({
            "alert_type": "Memory",
            "severity": memory_status,
            "message": memory_message,
            "action": memory_action,
            "created_at": time.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        })

    # ------------------------------
    # DISK ALERT
    # ------------------------------

    disk_info = psutil.disk_usage("/")

    disk_usage = disk_info.percent

    disk_status, disk_message, disk_action = get_recommendation(
        "DISK",
        disk_usage
    )

    if disk_status != "Healthy":

        alerts.append({
            "alert_type": "Disk",
            "severity": disk_status,
            "message": disk_message,
            "action": disk_action,
            "created_at": time.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        })

    return render_template(
        "alerts.html",
        alerts=alerts
    )


# ==================================================
# RUN FLASK SERVER
# ==================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False
    )
