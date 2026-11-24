"""Web version of the UMU Programs Explorer, built with Plotly Dash."""

from pathlib import Path

import os
import pandas as pd
import plotly.express as px
from dash import Dash, Input, Output, dcc, html, dash_table
from dash.dash_table.Format import Format, Scheme, Symbol

from umu_programs import load_analysis_data

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

final_candidates, school_programs = load_analysis_data(data_dir=DATA_DIR)

AXIS_OPTIONS = {
    "# of Peer Schools Offering": "SCHOOLS_OFFERING",
    "Total Completions": "TOTAL_COMPLETIONS",
    "# of Schools Offered Change": "SCHOOL_CHANGE",
    "Completion Change": "COMPLETION_CHANGE",
    "Completion % Change": "COMPLETION_PERCENT_CHANGE",
    "Projected Employment (2025)": "PROJECTED_EMPLOYMENT_2025",
    "Projected Employment (2035)": "PROJECTED_EMPLOYMENT_2035",
    "Projected Employment Change": "PROJECTED_EMPLOYMENT_CHANGE",
    "Projected Growth": "PROJECTED_GROWTH",
    "Annual Openings": "ANNUAL_OPENINGS",
}

SECTOR_OPTIONS = {
    "All Sectors": {
        "schools": "SCHOOLS_OFFERING",
        "completions": "TOTAL_COMPLETIONS",
        "school_change": "SCHOOL_CHANGE",
        "completion_change": "COMPLETION_CHANGE",
        "completion_percent_change": "COMPLETION_PERCENT_CHANGE",
    },
    "Public": {
        "schools": "PUBLIC_SCHOOLS",
        "completions": "PUBLIC_COMPLETIONS",
        "school_change": "PUBLIC_SCHOOL_CHANGE",
        "completion_change": "PUBLIC_COMPLETION_CHANGE",
        "completion_percent_change": "PUBLIC_COMPLETION_PERCENT_CHANGE",
    },
    "Private Nonprofit": {
        "schools": "PRIVATE_NONPROFIT_SCHOOLS",
        "completions": "PRIVATE_NONPROFIT_COMPLETIONS",
        "school_change": "PRIVATE_NONPROFIT_SCHOOL_CHANGE",
        "completion_change": "PRIVATE_NONPROFIT_COMPLETION_CHANGE",
        "completion_percent_change": "PRIVATE_NONPROFIT_COMPLETION_PERCENT_CHANGE",
    },
    "Private For-Profit": {
        "schools": "PRIVATE_FOR_PROFIT_SCHOOLS",
        "completions": "PRIVATE_FOR_PROFIT_COMPLETIONS",
        "school_change": "PRIVATE_FOR_PROFIT_SCHOOL_CHANGE",
        "completion_change": "PRIVATE_FOR_PROFIT_COMPLETION_CHANGE",
        "completion_percent_change": "PRIVATE_FOR_PROFIT_COMPLETION_PERCENT_CHANGE",
    },
}

app = Dash(__name__)
server = app.server

dropdown_style = {"minWidth": "190px", "flex": "1", "padding": "8px"}

app.layout = html.Div(
    [
        html.H1("UMU Programs Explorer"),
        html.P(
            "Explore peer-school program completions and projected workforce "
            "metrics. Select a point to view the schools offering that program in the table below."
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.Label("Degree level"),
                        dcc.Dropdown(
                            id="degree-filter",
                            options=[
                                {"label": x, "value": x}
                                for x in [
                                    "All Degrees", "Bachelor's", "Master's",
                                    "Doctorate"
                                ]
                            ],
                            value="All Degrees",
                            clearable=False,
                        ),
                    ],
                    style=dropdown_style,
                ),
                html.Div(
                    [
                        html.Label("Institution sector"),
                        dcc.Dropdown(
                            id="sector-filter",
                            options=[
                                {"label": x, "value": x}
                                for x in SECTOR_OPTIONS
                            ],
                            value="All Sectors",
                            clearable=False,
                        ),
                    ],
                    style=dropdown_style,
                ),
                html.Div(
                    [
                        html.Label("X-axis"),
                        dcc.Dropdown(
                            id="x-axis",
                            options=[
                                {"label": k, "value": v}
                                for k, v in AXIS_OPTIONS.items()
                            ],
                            value="SCHOOLS_OFFERING",
                            clearable=False,
                        ),
                    ],
                    style=dropdown_style,
                ),
                html.Div(
                    [
                        html.Label("Y-axis"),
                        dcc.Dropdown(
                            id="y-axis",
                            options=[
                                {"label": k, "value": v}
                                for k, v in AXIS_OPTIONS.items()
                            ],
                            value="PROJECTED_GROWTH",
                            clearable=False,
                        ),
                    ],
                    style=dropdown_style,
                ),
                html.Div(
                    [
                        html.Label("Point size"),
                        dcc.Dropdown(
                            id="point-size",
                            options=[
                                {"label": "None", "value": "None"}
                            ] + [
                                {"label": k, "value": v}
                                for k, v in AXIS_OPTIONS.items()
                            ],
                            value="None",
                            clearable=False,
                        ),
                    ],
                    style=dropdown_style,
                ),
            ],
            style={"display": "flex", "flexWrap": "wrap", "gap": "12px"},
        ),
        dcc.Graph(id="program-chart", style={"height": "850px"}),
        html.Hr(),
        html.H2("Program School Details"),
        html.Div(
            "Click a point in the chart to see the schools offering that program.",
            id="school-details",
        ),
    ],
    style={
        "maxWidth": "1500px",
        "margin": "0 auto",
        "padding": "24px",
        "fontFamily": "Arial, sans-serif",
    },
)


@app.callback(
    Output("program-chart", "figure"),
    Output("school-details", "children"),
    Input("degree-filter", "value"),
    Input("sector-filter", "value"),
    Input("x-axis", "value"),
    Input("y-axis", "value"),
    Input("point-size", "value"),
    Input("program-chart", "clickData"),
)
def update_dashboard(degree, sector, x_metric, y_metric, size_metric, click_data):
    df = final_candidates.copy()
    df["DEGREE_TYPE"] = df["DEGREE_LEVEL"].replace(
        {
            "Doctorate - Research/Scholarship": "Doctorate",
            "Doctorate - Professional Practice": "Doctorate",
            "Doctorate - Other": "Doctorate",
        }
    )

    if degree != "All Degrees":
        df = df[df["DEGREE_TYPE"] == degree].copy()

    sector_metrics = SECTOR_OPTIONS[sector]
    metric_mapping = {
        "SCHOOLS_OFFERING": sector_metrics["schools"],
        "TOTAL_COMPLETIONS": sector_metrics["completions"],
        "SCHOOL_CHANGE": sector_metrics["school_change"],
        "COMPLETION_CHANGE": sector_metrics["completion_change"],
        "COMPLETION_PERCENT_CHANGE": sector_metrics["completion_percent_change"],
    }
    actual_x = metric_mapping.get(x_metric, x_metric)
    actual_y = metric_mapping.get(y_metric, y_metric)
    actual_size = (
        metric_mapping.get(size_metric, size_metric)
        if size_metric != "None" else None
    )

    needed = [actual_x, actual_y] + ([actual_size] if actual_size else [])
    missing = [col for col in needed if col not in df.columns]
    if missing:
        fig = px.scatter(title=f"Selected metrics unavailable: {', '.join(missing)}")
        return fig, html.P("The selected metric is unavailable.")

    for col in needed:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=[actual_x, actual_y]).copy()

    if df.empty:
        fig = px.scatter(title="No programs match the current filters")
        return fig, html.P("No programs match the current filters.")

    if actual_size:
        df = df.dropna(subset=[actual_size]).copy()
        df["_PLOT_SIZE"] = df[actual_size].abs().replace(0, 1)

    labels = {value: label for label, value in AXIS_OPTIONS.items()}
    x_label = labels.get(x_metric, x_metric)
    y_label = labels.get(y_metric, y_metric)

    fig = px.scatter(
        df,
        x=actual_x,
        y=actual_y,
        color="DEGREE_TYPE",
        size="_PLOT_SIZE" if actual_size else None,
        hover_name="CIPTITLE",
        custom_data=["CIPCODE", "AWLEVEL", "DEGREE_TYPE"],
        labels={
            actual_x: x_label,
            actual_y: y_label,
            "DEGREE_TYPE": "Degree Type",
        },
        title=f"{sector} — {y_label} vs. {x_label}",
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{hovertext}</b><br>"
            "CIP Code: %{customdata[0]}<br>"
            "Degree: %{customdata[2]}<br>"
            f"{x_label}: %{{x:,.2f}}<br>"
            f"{y_label}: %{{y:,.2f}}<br>"
            "<i>Click this point to see schools offering the program</i>"
            "<extra></extra>"
        )
    )
    fig.update_layout(
        height=850,
        autosize=True,
        margin=dict(l=45, r=25, t=65, b=45),
        xaxis_title=x_label,
        yaxis_title=y_label,
        legend_title="Degree Type",
    )
    fig.add_hline(y=0, line_width=1, line_dash="dash", line_color="gray")
    fig.add_vline(x=0, line_width=1, line_dash="dash", line_color="gray")

    details = html.P(
        "Click a point in the chart to see the schools offering that program."
    )
    if click_data and click_data.get("points"):
        point = click_data["points"][0]
        custom = point.get("customdata")
        if custom and len(custom) >= 3:
            cipcode, awlevel, degree_type = custom[:3]
            rows = school_programs[
                (school_programs["CIPCODE"].astype(str) == str(cipcode))
                & (school_programs["AWLEVEL"].astype(str) == str(awlevel))
            ].copy()

            if sector != "All Sectors":
                sector_lookup = {
                    "Public": "Public",
                    "Private Nonprofit": "Private nonprofit",
                    "Private For-Profit": "Private for-profit",
                }
                rows = rows[
                    rows["SECTOR_NAME"] == sector_lookup[sector]
                ].copy()

            rows = rows.sort_values(
                ["COMPLETIONS", "INSTNM"], ascending=[False, True]
            )
            program_title = (
                rows["CIPTITLE"].dropna().iloc[0]
                if not rows.empty and rows["CIPTITLE"].notna().any()
                else f"CIP {cipcode}"
            )
            details = html.Div(
                [
                    html.H3(f"Schools offering: {program_title}"),
                    html.P(
                        f"Degree: {degree_type} | Schools shown: {len(rows)}"
                    ),
                    dash_table.DataTable(
                        data=[
                            {
                                "School": r.INSTNM,
                                "City": r.CITY,
                                "State": r.STABBR,
                                "Sector": r.SECTOR_NAME,
                                "2025 Completions": int(r.COMPLETIONS),
                                "2021 Completions": int(r.COMPLETIONS_2021),
                                "Completions % Change": (
                                    None
                                    if pd.isna(r.COMPLETION_PERCENT_CHANGE)
                                    else float(r.COMPLETION_PERCENT_CHANGE)
                                ),
                            }
                            for r in rows.itertuples(index=False)
                        ],
                        columns=[
                            {"name": "School", "id": "School"},
                            {"name": "City", "id": "City"},
                            {"name": "State", "id": "State"},
                            {"name": "Sector", "id": "Sector"},
                            {"name": "2025 Completions", "id": "2025 Completions"},
                            {"name": "2021 Completions", "id": "2021 Completions"},
                            {
                                "name": "Completions % Change",
                                "id": "Completions % Change",
                                "type": "numeric",
                                "format": Format(
                                    precision=2,
                                    scheme=Scheme.fixed,
                                    symbol=Symbol.yes,
                                    symbol_suffix="%",
                                ),
                            },
                        ],
                        style_data_conditional=[
                            {
                                "if": {
                                    "column_id": "Completions % Change",
                                    "filter_query": "{Completions % Change} > 0",
                                },
                                "color": "green",
                                "fontWeight": "bold",
                            },
                            {
                                "if": {
                                    "column_id": "Completions % Change",
                                    "filter_query": "{Completions % Change} < 0",
                                },
                                "color": "red",
                                "fontWeight": "bold",
                            },
                        ],
                        page_size=20,
                        sort_action="native",
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "textAlign": "left",
                            "padding": "8px",
                            "whiteSpace": "normal",
                            "height": "auto",
                        },
                    ) if not rows.empty else html.P(
                        "No schools were found for this program under the selected sector."
                    ),
                ]
            )

    return fig, details


if __name__ == "__main__":
    app.run(
        debug=False,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8050))
    )
