import mimetypes, os, secrets, sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from storage import make_storage

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ALLOWED = {"pdf", "txt", "png", "jpg", "jpeg", "gif", "docx", "xlsx", "pptx", "csv", "zip"}
MAX_MB = int(os.getenv("MAX_MB", "10"))


def create_app(data_dir=None):
    data = Path(data_dir or "data")
    data.mkdir(exist_ok=True)
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
                      MAX_CONTENT_LENGTH=MAX_MB * 1024 * 1024,
                      SESSION_COOKIE_SAMESITE="Lax")
    store = make_storage(data / "files")

    def db():
        con = sqlite3.connect(data / "users.db")
        con.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE, pw TEXT)")
        return con

    def login_required(view):
        @wraps(view)
        def inner(*a, **k):
            if "uid" not in session:
                return redirect(url_for("login"))
            return view(*a, **k)
        return inner

    def prefix():
        return f"user-{session['uid']}/"

    def key_for(name):
        if name != secure_filename(name) or not store.exists(prefix() + name):
            abort(404)
        return prefix() + name

    @app.before_request
    def csrf():
        session.setdefault("csrf", secrets.token_hex(16))
        if request.method == "POST":
            sent = request.headers.get("X-CSRF") or request.form.get("csrf")
            if sent != session["csrf"]:
                abort(400, "Session expired. Reload the page.")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            name = request.form.get("name", "").strip().lower()
            pw = request.form.get("password", "")
            con = db()
            if request.form.get("action") == "register":
                if len(name) < 3 or len(pw) < 8:
                    flash("Username needs 3+ characters, password 8+.")
                    return redirect(url_for("login"))
                try:
                    with con:
                        con.execute("INSERT INTO users(name, pw) VALUES(?, ?)", (name, generate_password_hash(pw)))
                except sqlite3.IntegrityError:
                    flash("That username is taken.")
                    return redirect(url_for("login"))
            row = con.execute("SELECT id, pw FROM users WHERE name=?", (name,)).fetchone()
            con.close()
            if row and check_password_hash(row[1], pw):
                session.clear()
                session.update(uid=row[0], name=name)
                return redirect(url_for("home"))
            flash("Wrong username or password.")
        return render_template("index.html", files=None)

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def home():
        files = sorted(store.list(prefix()), key=lambda f: f["date"], reverse=True)
        for f in files:
            f["type"] = mimetypes.guess_type(f["name"])[0] or "unknown"
            f["when"] = f["date"].astimezone().strftime("%d %b %Y, %H:%M")
        return render_template("index.html", files=files, max_mb=MAX_MB,
                               accept=",".join("." + e for e in sorted(ALLOWED)))

    @app.post("/upload")
    @login_required
    def upload():
        file = request.files.get("file")
        if not file or not file.filename:
            return jsonify(error="Choose a file first."), 400
        stem, dot, ext = file.filename.rpartition(".")
        ext = ext.lower()
        if not dot or ext not in ALLOWED:
            return jsonify(error="This file type is not allowed."), 400
        stem = secure_filename(stem) or "file"
        name, n = f"{stem}.{ext}", 1
        try:
            while store.exists(prefix() + name):
                name, n = f"{stem}_{n}.{ext}", n + 1
            store.save(prefix() + name, file.stream, mimetypes.guess_type(name)[0])
        except Exception:
            app.logger.exception("upload failed")
            return jsonify(error="Storage error. Please try again."), 502
        return jsonify(name=name)

    @app.get("/download/<name>")
    @login_required
    def download(name):
        key = key_for(name)
        link = store.link(key, name)
        if link:
            return redirect(link)
        return send_file(store.path(key).resolve(), as_attachment=True, download_name=name)

    @app.post("/delete/<name>")
    @login_required
    def delete(name):
        store.delete(key_for(name))
        flash(f"Deleted {name}")
        return redirect(url_for("home"))

    @app.errorhandler(413)
    def too_big(_):
        return jsonify(error=f"File is larger than {MAX_MB} MB."), 413

    return app


if __name__ == "__main__":
    create_app().run(debug=False)
