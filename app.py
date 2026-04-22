from flask import Flask, render_template, request, redirect, send_file, session
from pymongo import MongoClient
from werkzeug.utils import secure_filename
import os
import uuid
import requests
from datetime import datetime
import pdfplumber
from google import genai
import cloudinary
import cloudinary.uploader
from bson import ObjectId


app = Flask(__name__)


cloudinary.config(
    cloud_name="dm03ynxfn",
    api_key="918786581976583",
    api_secret="8z-aMoP9uBszj5TRu32j4w4sZqU"
)



client = genai.Client(api_key="AIzaSyCMr-yBEfA-t73RQVQpQO9H6gDoVCup5h0")

app.secret_key = "pettava_secret"




# MongoDB Connection
mongo_client = MongoClient("mongodb+srv://sagar:sagar123@sagar.bslfpky.mongodb.net/?appName=Sagar")
db = mongo_client["pettava"]

users = db["users"]
resources = db["resources"]


# ---------------- HOME ----------------

@app.route("/")
def home():
    return render_template("home.html")


# ---------------- STUDENT LOGIN ----------------
@app.route("/student/login", methods=["GET","POST"])
def student_login():

    if request.method == "POST":

        email = request.form["email"].strip()
        password = request.form["password"].strip()

        user = users.find_one({
            "email": email,
            "password": password,
            "role": "student"
        })

        if user:
            session["user"] = user["name"]
            session["role"] = "student"
            return redirect("/student")
        else:
            return "Invalid email or password"

    return render_template("login.html", role="Student")

# ---------------- STUDENT SIGNUP ----------------

@app.route("/student/signup", methods=["GET","POST"])
def student_signup():

    if request.method == "POST":

        user = {
            "name":request.form["name"],
            "email":request.form["email"],
            "password":request.form["password"],
            "role":"student"
        }

        users.insert_one(user)

        return redirect("/student/login")

    return render_template("signup.html", role="Student")


# ---------------- TEACHER LOGIN ----------------

@app.route("/teacher/login", methods=["GET","POST"])
def teacher_login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        user = users.find_one({
            "email":email,
            "password":password,
            "role":"teacher"
        })

        if user:
            session["user"] = user["name"]
            session["role"] = "teacher"
            return redirect("/teacher")

    return render_template("login.html", role="Teacher")


# ---------------- TEACHER SIGNUP ----------------

@app.route("/teacher/signup", methods=["GET","POST"])
def teacher_signup():

    if request.method == "POST":

        user = {
            "name":request.form["name"],
            "email":request.form["email"],
            "password":request.form["password"],
            "role":"teacher"
        }

        users.insert_one(user)

        return redirect("/teacher/login")

    return render_template("signup.html", role="Teacher")


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


# ---------------- STUDENT PORTAL ----------------

@app.route("/student")
def student():

    if "role" not in session:
        return redirect("/student/login")

    query = request.args.get("search")

    if query:
        data = list(resources.find({
            "$or":[
                {"subject":{"$regex":query,"$options":"i"}},
                {"subject_id":{"$regex":query,"$options":"i"}},
                {"teacher_name":{"$regex":query,"$options":"i"}}
            ]
        }))
        # YAHA THODA CHANGE KIYA HAI     data=[] ye tha-------------------------------------------------------------------------------------
    else:
         data = list(resources.find().sort("_id", -1))

    return render_template("student.html", resources=data)


# ---------------- TEACHER PORTAL ----------------

@app.route("/teacher")
def teacher():

    if "role" not in session or session["role"] != "teacher":
        return redirect("/teacher/login")

    data = list(resources.find())

    return render_template("teacher.html", resources=data)

# ---------------- UPLOAD RESOURCE ----------------


@app.route("/student/upload", methods=["GET","POST"])
def student_upload():

        if "role" not in session:
            return redirect("/student/login")

        if request.method == "POST":

            subject = request.form["subject"]
            subject_id = request.form["subject_id"]
            student_name = request.form["student_name"]
            unit = request.form["unit"]
            category = request.form["category"]


            
            

            
            file = request.files["file"]

            upload_result = cloudinary.uploader.upload(
                file,
                resource_type="raw"   # IMPORTANT for PDF
            )

            file_url = upload_result["secure_url"]


            resource = {

                "subject": subject,
                "subject_id": subject_id,
                "student_name": student_name,
                "unit": unit,
                "category": category,
                "file_url": file_url,
                "verified": False,
                "date": datetime.now().strftime("%d %b %Y  %I:%M %p")

            }

            resources.insert_one(resource)

            return redirect("/student")
        return render_template("student_upload.html")

@app.route("/upload", methods=["GET","POST"])
def upload():

    if "role" not in session or session["role"] != "teacher":
        return redirect("/teacher/login")

    if request.method == "POST":

        subject = request.form["subject"]
        subject_id = request.form["subject_id"]
        teacher_name = request.form["teacher_name"]
        unit = request.form["unit"]
        category = request.form["category"]
        youtube = request.form["youtube"]

        # 🔴 DUPLICATE CHECK
        existing = resources.find_one({
            "subject": subject,
            "subject_id": subject_id,
            "unit": unit,
            "category": category
        })

        if existing:
            return "Duplicate resource already uploaded."

        file = request.files["file"]

        upload_result = cloudinary.uploader.upload(
            file,
            resource_type="raw"
        )

        file_url = upload_result["secure_url"]

        resource = {
            "subject": subject,
            "subject_id": subject_id,
            "teacher_name": teacher_name,
            "unit": unit,
            "category": category,
            "file_url": file_url,
            "youtube": youtube,
            "verified": True,
            "date": datetime.now().strftime("%d %b %Y  %I:%M %p")
        }

        resources.insert_one(resource)

        return redirect("/teacher")

    return render_template("upload.html")


# ---------------- FILE PREVIEW ----------------

@app.route("/preview/<id>")
def preview(id):

    resource = resources.find_one({"_id": ObjectId(id)})
    if not resource:
        return "File not found"
    
    file_url = resource["file_url"]

    

    # UNIQUE TEMP FILE NAME
    temp_file = f"temp_{uuid.uuid4()}.pdf"

    # Cloudinary se file download
    r = requests.get(file_url, timeout=10)
    with open(temp_file, "wb") as f:
        f.write(r.content)

    try:
        summary = quick_summary(temp_file)
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)

    return render_template("preview.html", file_url=file_url, summary=summary)


# ---------------- DOWNLOAD ----------------

@app.route("/download/<id>")
def download(id):

    resource = resources.find_one({"_id": ObjectId(id)})
    if not resource:
        return "File not found"
    
    return redirect(resource["file_url"])

@app.route("/ai-chat", methods=["POST"])
def ai_chat():

    data = request.get_json()
    user_message = data.get("message")

    try:
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=user_message
        )

        reply = response.text

        return {"reply": reply}

    except Exception as e:
        print("Gemini error:", e)
        return {"reply": "AI is currently unavailable"}

# ---------------- SERVE FILE ----------------



def quick_summary(filepath):

    text = ""

    try:
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages[:2]:
                content = page.extract_text()
                if content:
                    text += content
    except:
        text = "Preview not available."

    return text[:500]

# ---------------- RUN APP ----------------

if __name__ == "__main__":

    app.run(debug=True)