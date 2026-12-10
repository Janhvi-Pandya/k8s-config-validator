from flask import Flask              # Flask: a small Python web framework

app = Flask(__name__)                # create the web app object

@app.route("/")                      # when someone requests "/" ...
def home():
    return "hello from sample-app\n" # ... send back this text

@app.route("/healthz")               # "am I alive?" endpoint, used by the liveness probe in Lesson 5
def healthz():
    return "ok", 200                 # 200 = HTTP success code

@app.route("/ready")                 # "can I take traffic?" endpoint, used by the readiness probe in Lesson 5
def ready():
    return "ready", 200

if __name__ == "__main__":           # only runs when started directly with "python main.py"
    app.run(host="0.0.0.0", port=5000)  # 0.0.0.0 = listen on all interfaces; needed inside a container