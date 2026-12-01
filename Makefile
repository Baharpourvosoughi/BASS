.PHONY: install app dashboard demo demo-dashboard simulation test clean-demo

install:            ## install everything needed
	pip install -r requirements.txt

app:                ## terminal app on your own data
	python main.py

dashboard:          ## web dashboard on your own data
	streamlit run app/dashboard.py

demo:               ## create demo data, train its model, open the terminal app on it
	python experiments/seed_demo_data.py
	python experiments/train_model.py --db data/demo.db
	BASS_DB_PATH=data/demo.db python main.py

demo-dashboard:     ## web dashboard on the demo data (run `make demo` first)
	BASS_DB_PATH=data/demo.db streamlit run app/dashboard.py

simulation:         ## compare suggestion policies on simulated people
	python experiments/simulation_study.py

test:               ## run the automated tests
	python -m pytest -q

clean-demo:         ## remove the demo database and its model (your own data is not touched)
	rm -f data/demo.db models/demo_completion_model.joblib
