DRIVELOG - CAR JOURNEY MANAGEMENT

FILES
-----
app.py
requirements.txt
templates/index.html
static/style.css
static/script.js

The SQLite database file car_records.db is created automatically beside app.py.

RUN ON WINDOWS
--------------
1. Install Python 3 if it is not already installed.
2. Open this project folder in VS Code.
3. Open Terminal > New Terminal.
4. (Optional but recommended) Create a virtual environment:
       py -m venv .venv
       .venv\Scripts\activate
5. Install the dependency:
       py -m pip install -r requirements.txt
6. Start the website:
       py app.py
7. Open this address in your browser:
       http://127.0.0.1:5000

HOW IT WORKS
------------
- Page 1 accepts the initial odometer reading.
- Trip ID and departure date/time are generated automatically.
- The app switches to Page 2 while a trip is unfinished.
- When the final KM field loses focus, the first valid final reading and
  arrival timestamp are saved to the database.
- Enter the toll and submit Complete Journey to finish the trip.
- Fuel cost is calculated as distance x Rs. 10.
- Total expense is fuel cost + toll.
- Closing and reopening the app restores an unfinished trip.
- Completed records are stored in car_records.db.

IMPORTANT
---------
Keep car_records.db safe and make regular backup copies.
The website is local to this computer; it is not published on the internet.
The Google Fonts import is optional; the site uses fallback fonts if offline.
