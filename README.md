# UMU Programs Explorer

This project separates the analysis code from the user-facing Jupyter notebook.
The notebook only loads the data and launches the interactive program explorer.

## 1. Folder structure

Keep your source data in the following locations:

```text
umu_programs/
├── program_analysis.ipynb
├── requirements.txt
├── README.md
├── umu_programs/
│   ├── __init__.py
│   ├── data.py
│   └── visualization.py
└── data/
    ├── IPEDS_Schools.xlsx
    ├── IPEDS/
    │   ├── c2021_a.csv
    │   └── c2025_a.csv
    ├── CIP/
    │   └── CIP2020_SOC2018_Crosswalk.xlsx
    └── BLS/
        └── projections2025.csv
```

The source data files are not included in this code package. Place your licensed/current source files in the matching folders.

The current explorer uses the 2021 and 2025 IPEDS completion files for the comparison and the 2025 BLS projections file. The original notebook also read annual BLS state employment files to create a historical summary, but that summary was not used in the final chart or school table, so those files are not required by this refactored chart workflow.

## 2. Install

Open a terminal in the project root and run:

```bash
python -m pip install -r requirements.txt
```

Or run the first setup cell in the notebook:

```python
%pip install -r requirements.txt
```

For Jupyter, make sure the notebook kernel is using the same Python environment where the packages were installed.

## 3. Run the notebook

Open `program_analysis.ipynb` and run the two cells.

Cell 1 installs dependencies (first run only):

```python
%pip install -r requirements.txt
```

Cell 2 loads the data and displays the explorer:

```python
from umu_programs import load_analysis_data, display_program_explorer

final_candidates, school_programs = load_analysis_data(data_dir="data")
display_program_explorer(final_candidates, school_programs)
```

## 4. What the user can do

- Filter the chart by degree level and institution sector.
- Choose the X-axis, Y-axis, and optional point-size metric.
- Click a program point to show the schools offering that program.
- Review each school's city, state, sector, and 2025 completions.

## 5. Configuration

The default settings in `load_analysis_data` are Ohio (`state="OH"`), UMU's UNITID (`umu_unitid=204185`), the 2021 comparison year, and 2025 current data. These can be changed when calling the function if the source files and comparison logic support those changes.

## Notes

- The school table is based on the selected current-year IPEDS completions file.
- The chart and detail table are interactive in a Jupyter environment that supports `ipywidgets` and Plotly `FigureWidget`.
- The package expects the IPEDS workbook sheet to be named `All Colleges` and the CIP crosswalk sheet to be named `CIP-SOC`.
