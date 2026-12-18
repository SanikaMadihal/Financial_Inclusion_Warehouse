# Financial Inclusion Analytics Warehouse

A reproducible analytics project that turns synthetic microfinance loan and payment data into a tested SQLite warehouse, trusted KPIs, and an interactive dashboard. It is built for learners and analysts exploring data quality, portfolio health, collections, loan vintages, and digital payment growth.

![Portfolio health dashboard](docs/dashboard_1_portfolio_health.png)

---
## ✨ Key Features

- **Repeatable analytics pipeline:** Generates synthetic data, loads and profiles it, runs data-quality checks, builds warehouse models, and computes KPIs.
- **Trust labels for metrics:** Tracks rebuilt, corrected, removed, and unreconciled records so dashboard users can assess the data behind each view.
- **Interactive portfolio dashboard:** Explore portfolio health, collection efficiency, vintage curves, and digital growth with Streamlit filters and charts.
- **Self-checking data quality:** Includes 44 checks across raw and modeled data, plus mutation checks that verify gate tests catch deliberately broken data.

---
## 🛠️ Tech Stack

- **Application and data pipeline:** Python 3.10+, pandas, NumPy
- **Dashboard and visualization:** Streamlit, Altair, Matplotlib
- **Warehouse and transformations:** SQLite, SQL
- **Testing:** SQL-based data-quality checks and Python mutation checks

---
## 🚀 Getting Started

### Prerequisites

- Python 3.10 or later
- pip

### Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/SanikaMadihal/Financial_Inclusion_Warehouse.git
   cd Financial_Inclusion_Warehouse
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Build the warehouse and reports**

   ```bash
   python run_pipeline.py --png
   ```

   This generates the synthetic source data, rebuilds `data/warehouse.db`, runs profiling and data-quality checks, and updates the KPI and report outputs. The database and raw CSVs are generated locally and are intentionally not stored in Git.

4. **Run the dashboard**

   ```bash
   streamlit run dashboard/app.py
   ```

   Open the local URL printed by Streamlit in your browser.

---
## 📖 Usage

Run the end-to-end pipeline, then open the dashboard:

```bash
python run_pipeline.py --png
streamlit run dashboard/app.py
```

To verify that the data-quality gate tests detect broken data:

```bash
python tests/mutation_check.py
```

---
## 🏗️ Architecture

The pipeline generates synthetic loan, payment, and monthly loan data; loads it into SQLite; profiles and tests the raw records; then applies SQL staging and warehouse models. KPI queries and trust-label queries feed the Streamlit dashboard and the reports in `output/`.

See the [warehouse schema diagram](docs/schema.png), [KPI definitions](docs/KPI_definitions.md), and [project write-up](docs/writeup.md).

---
## 🗺️ Roadmap

- [x] Synthetic data generation and SQLite warehouse
- [x] SQL staging, marts, and KPI models
- [x] Data-quality checks and mutation checks
- [x] Interactive dashboard with trust labels
- [ ] Add automated CI for the pipeline and checks
- [ ] Deploy the dashboard for public access

---
## 🤝 Contributing

Contributions are welcome. Open an issue to discuss a change, or submit a pull request.

1. Fork the project.
2. Create a feature branch (`git checkout -b feature/AmazingFeature`).
3. Commit your changes (`git commit -m "Add some AmazingFeature"`).
4. Push the branch (`git push origin feature/AmazingFeature`).
5. Open a pull request.

---
## 📄 License

No license has been specified yet. Please contact the repository owner before reusing or distributing this project.
