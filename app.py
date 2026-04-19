# KNJIŽNICE
# ------------------------------------------------------------------------------------------------
from flask import Flask, render_template, request, redirect, session, flash
import mysql.connector
import os
from datetime import datetime
import requests
from werkzeug.utils import secure_filename
from flask_mail import Mail, Message
# ------------------------------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = "geslo1234"

UPLOAD_FOLDER = "static/uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = "miha.novvak@gmail.com"  
app.config["MAIL_PASSWORD"] = "mspucdmfqgbqebiw"

mail = Mail(app)


db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="zaklucna"
)
# ------------------------------------------------------------------------------------------------
def je_prijavljen_admin():
    return session.get("admin_prijavljen", False)


@app.route("/")
def glavna():
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM novice ORDER BY datum DESC")
    novice = cursor.fetchall()

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": 46.23,
        "longitude": 14.17,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
        "timezone": "Europe/Ljubljana"
    }

    vreme = {
        "temp": "Ni podatka",
        "vlaznost": "Ni podatka",
        "veter": "Ni podatka",
        "opis": "Podatki niso na voljo"
    }

    try:
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()

        current = data["current"]

        weather_descriptions = {
            0: "Jasno",
            1: "Delno oblačno",
            2: "Zmerno oblačno",
            3: "Oblačno",
            45: "Megla",
            48: "Ivje",
            51: "Rahlo rosenje",
            61: "Dež",
            63: "Zmeren dež",
            65: "Močan dež",
            71: "Sneg",
            73: "Zmeren sneg",
            75: "Močan sneg",
            95: "Nevihta"
        }

        opis = weather_descriptions.get(current["weather_code"], "Neznano")

        vreme = {
            "temp": round(current["temperature_2m"]),
            "vlaznost": current["relative_humidity_2m"],
            "veter": round(current["wind_speed_10m"], 1),
            "opis": opis
        }

    except Exception as e:
        print("Napaka pri pridobivanju vremena:", e)

    return render_template("glavna_stran.html", novice=novice, vreme=vreme)
@app.route("/o-drustvu")
@app.route("/o-drustvu.html")
def o_drustvu():
    zgodovina_podatki = {
        "ustanovitev": 1898,
        "trenutno_leto": datetime.now().year,
        "clani_aktivni": "približno 40–50",
        "mladina": "okoli 15",
    }
    return render_template("o-drustvu.html", zgodovina=zgodovina_podatki, trenutno_leto=datetime.now().year)

@app.route("/admin/prijava", methods=["GET", "POST"])
def admin_prijava():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        geslo = request.form.get("geslo", "").strip()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT id, ime, geslo FROM admini WHERE email = %s", (email,))
        rezultat = cursor.fetchone()
        if rezultat and rezultat["geslo"] == geslo:
            session["admin_prijavljen"] = True
            session["admin_email"] = email
            session["admin_ime"] = rezultat["ime"] if rezultat["ime"] else "Admin"
            flash("Uspešno prijavljen kot admin.", "success")
            return redirect("/")
        else:
            flash("Napačen email ali geslo.", "danger")
    return render_template("admin_prijava.html")

@app.route("/admin/dodaj-novico", methods=["GET", "POST"])
def dodaj_novico():
    if not je_prijavljen_admin():
        flash("Za dodajanje novic se morate prijaviti kot admin.", "warning")
        return redirect("/admin/prijava")
    if request.method == "POST":
        naslov = request.form.get("naslov", "").strip()
        kratek_opis = request.form.get("kratek_opis", "").strip()
        vsebina = request.form.get("vsebina", "").strip()
        slika_file = request.files.get("slika")
        ime_slike = None
        if slika_file and slika_file.filename != "":
            ime_slike = secure_filename(slika_file.filename)
            slika_file.save(os.path.join(app.config["UPLOAD_FOLDER"], ime_slike))
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO novice (naslov, kratek_opis, vsebina, slika) VALUES (%s, %s, %s, %s)",
            (naslov, kratek_opis, vsebina, ime_slike)
        )
        db.commit()
        flash("Novica shranjena!", "success")
    return render_template("dodaj_novico.html")

@app.route("/admin/brisanje-novic", methods=["GET", "POST"])
def brisi_novico():
    if not je_prijavljen_admin():
        flash("Za brisanje novic se morate prijaviti kot admin.", "warning")
        return redirect("/admin/prijava")

    cursor = db.cursor(dictionary=True)

    if request.method == "POST":
        novica_id = request.form.get("novica_id")
        if novica_id:
            cursor.execute("DELETE FROM novice WHERE id = %s", (novica_id,))
            db.commit()
            flash("Novica izbrisana!", "success")
            return redirect("/admin/brisanje-novic")

    cursor.execute("SELECT * FROM novice ORDER BY datum DESC")
    novice = cursor.fetchall()
    return render_template("brisanje_novic.html", novice=novice)

@app.route("/admin/odjava")
def admin_odjava():
    session.pop("admin_prijavljen", None)
    session.pop("admin_email", None)
    session.pop("admin_ime", None)
    flash("Uspešno odjavljen.", "info")
    return redirect("/")

@app.route("/gasilci")
def seznam():
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM gasilci")
    gasilci = cursor.fetchall()
    return render_template("gasilci.html", gasilci=gasilci)

@app.route("/dodaj", methods=["POST"])
def dodaj():
    ime = request.form["ime"]
    priimek = request.form["priimek"]
    cin = request.form["cin"]
    telefon = request.form["telefon"]
    email = request.form["email"]
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO gasilci (ime, priimek, cin, telefon, email) VALUES (%s, %s, %s, %s, %s)",
        (ime, priimek, cin, telefon, email)
    )
    db.commit()
    return redirect("/gasilci")

@app.route("/kontakt", methods=["GET", "POST"])
def kontakt():
    if request.method == "POST":
        ime = request.form["ime"]
        email = request.form["email"]
        sporocilo = request.form["sporocilo"]
        msg = Message(
            subject=f"NOVO SPOROČILO {ime}",
            sender=app.config["MAIL_USERNAME"],
            recipients=[
                "miha.novvak@gmail.com"
            ]
        )
        msg.body = f"""
        Ime:  {ime}
        Email:  {email}
        Sporočilo:  {sporocilo}"""
        mail.send(msg)
        return redirect("/kontakt")
    return render_template("kontakt.html")

@app.route("/odbor")
def odbor():
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM odbor")
    clani = cursor.fetchall()
    return render_template("odbor.html", clani=clani)

@app.route("/prvi-posredovalci")
def prvi_posredovalci():
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM prvi_posredovalci")
    posredovalci = cursor.fetchall()
    return render_template("prvi_posredovalci.html", posredovalci=posredovalci)

@app.route("/operativa")
def operativa():
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM intervencije ORDER BY datum DESC, id DESC LIMIT 6")
    intervencije = cursor.fetchall()
    cursor.execute("SELECT * FROM oprema ORDER BY kategorija ASC, naziv ASC")
    oprema = cursor.fetchall()
    return render_template("operativa.html", intervencije=intervencije, oprema=oprema)

@app.route("/admin/dodaj-opremo", methods=["GET", "POST"])
def dodaj_opremo():
    if not je_prijavljen_admin():
        flash("Za dodajanje opreme se morate prijaviti kot admin.", "warning")
        return redirect("/admin/prijava")
    
    if request.method == "POST":
        naziv = request.form.get("naziv", "").strip()
        kategorija = request.form.get("kategorija", "").strip()
        opis = request.form.get("opis", "").strip()
        stanje = request.form.get("stanje", "Na voljo")
        
        slika_file = request.files.get("slika")
        ime_slike = None
        if slika_file and slika_file.filename and allowed_file(slika_file.filename):
            ime_slike = secure_filename(slika_file.filename)
            slika_file.save(os.path.join(app.config["UPLOAD_FOLDER"], ime_slike))
        
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO oprema (naziv, kategorija, opis, slika, stanje)
            VALUES (%s, %s, %s, %s, %s)
        """, (naziv, kategorija, opis, ime_slike, stanje))
        db.commit()
        
        flash("Oprema uspešno dodana!", "success")
        return redirect("/operativa")
    
    return render_template("admin_dodaj_opremo.html")

@app.route("/admin/dodaj-intervencijo", methods=["GET", "POST"])
def dodaj_intervencijo():
    if not je_prijavljen_admin():
        flash("Za dodajanje intervencij se morate prijaviti kot admin.", "warning")
        return redirect("/admin/prijava")
    
    if request.method == "POST":
        datum = request.form.get("datum")
        vrsta = request.form.get("vrsta", "").strip()
        naslov = request.form.get("naslov", "").strip()
        lokacija = request.form.get("lokacija", "").strip()
        opis = request.form.get("opis", "").strip()
        
        slika_file = request.files.get("slika")
        ime_slike = None
        if slika_file and slika_file.filename and allowed_file(slika_file.filename):
            ime_slike = secure_filename(slika_file.filename)
            slika_file.save(os.path.join(app.config["UPLOAD_FOLDER"], ime_slike))
        
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO intervencije (datum, vrsta, naslov, lokacija, opis, slika)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (datum, vrsta, naslov, lokacija, opis, ime_slike))
        db.commit()
        
        flash("Intervencija uspešno dodana!", "success")
        return redirect("/operativa")
    return render_template("admin_dodaj_intervencijo.html")

if __name__ == "__main__":
    app.run(debug=True, port=40)