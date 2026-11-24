"""Interactive Plotly chart and school-level click-through table."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import ipywidgets as widgets
from IPython.display import display, clear_output, HTML

AXIS_OPTIONS = {
    "Peer Schools": "SCHOOLS_OFFERING",
    "Total Completions": "TOTAL_COMPLETIONS",
    "Schools Offered Change": "SCHOOL_CHANGE",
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


def display_program_explorer(final_candidates, school_programs):
    """
    Display the interactive program scatterplot.

    Users can filter by degree and sector, choose chart axes and point size,
    then click a program point to display the schools offering it.
    """
    candidates = final_candidates.copy()
    schools = school_programs.copy()

    required_candidate_cols = {
        "CIPCODE", "AWLEVEL", "DEGREE_LEVEL", "CIPTITLE"
    }
    missing = required_candidate_cols - set(candidates.columns)
    if missing:
        raise ValueError(
            f"final_candidates is missing required columns: {sorted(missing)}"
        )

    # Stretch outputs to the full notebook/editor width (VS Code Jupyter).
    full_width = widgets.Layout(width="100%", min_width="100%")
    plot_output = widgets.Output(layout=full_width)
    table_output = widgets.Output(layout=full_width)

    degree_widget = widgets.Dropdown(
        options=[
            "All Degrees", "Bachelor's", "Master's", "Doctorate"
        ],
        value="All Degrees",
        description="Degree:",
        layout=widgets.Layout(width="48%", min_width="220px"),
    )
    sector_widget = widgets.Dropdown(
        options=list(SECTOR_OPTIONS),
        value="All Sectors",
        description="Sector:",
        layout=widgets.Layout(width="48%", min_width="220px"),
    )
    x_widget = widgets.Dropdown(
        options=AXIS_OPTIONS,
        value="SCHOOLS_OFFERING",
        description="X-axis:",
        layout=widgets.Layout(width="32%", min_width="220px"),
    )
    y_widget = widgets.Dropdown(
        options=AXIS_OPTIONS,
        value="PROJECTED_GROWTH",
        description="Y-axis:",
        layout=widgets.Layout(width="32%", min_width="220px"),
    )
    size_widget = widgets.Dropdown(
        options={"None": None, **AXIS_OPTIONS},
        value=None,
        description="Point size:",
        layout=widgets.Layout(width="32%", min_width="220px"),
    )

    def show_school_table(cipcode, awlevel, degree_type, selected_sector):
        rows = schools[
            (schools["CIPCODE"] == cipcode)
            & (schools["AWLEVEL"] == awlevel)
        ].copy()

        if selected_sector != "All Sectors":
            # Map display labels to the names in the source table.
            sector_lookup = {
                "Public": "Public",
                "Private Nonprofit": "Private nonprofit",
                "Private For-Profit": "Private for-profit",
            }
            rows = rows[
                rows["SECTOR_NAME"] == sector_lookup[selected_sector]
            ].copy()

        rows = rows.sort_values(
            ["COMPLETIONS", "INSTNM"], ascending=[False, True]
        )

        with table_output:
            clear_output(wait=True)
            program_title = (
                rows["CIPTITLE"].dropna().iloc[0]
                if not rows.empty and rows["CIPTITLE"].notna().any()
                else f"CIP {cipcode}"
            )
            display(HTML(
                f"<h3>Schools offering: {program_title}</h3>"
                f"<p><b>Degree:</b> {degree_type}"
                f" &nbsp; | &nbsp; <b>Schools shown:</b> {len(rows)}</p>"
            ))
            if rows.empty:
                display(HTML(
                    "<p>No schools were found for this program "
                    "under the selected sector.</p>"
                ))
                return

            table = rows[
                ["INSTNM", "CITY", "STABBR", "SECTOR_NAME", "COMPLETIONS"]
            ].rename(columns={
                "INSTNM": "School",
                "CITY": "City",
                "STABBR": "State",
                "SECTOR_NAME": "Sector",
                "COMPLETIONS": "2025 Completions",
            })
            display(
                table.style
                .format({"2025 Completions": "{:,.0f}"})
                .hide(axis="index")
                .set_properties(**{"text-align": "left", "padding": "7px"})
            )

    def update_plot(degree, sector, x_metric, y_metric, size_metric):
        df = candidates.copy()
        df["DEGREE_TYPE"] = df["DEGREE_LEVEL"].replace({
            "Doctorate - Research/Scholarship": "Doctorate",
            "Doctorate - Professional Practice": "Doctorate",
            "Doctorate - Other": "Doctorate",
        })
        if degree != "All Degrees":
            df = df[df["DEGREE_TYPE"] == degree].copy()

        sector_metrics = SECTOR_OPTIONS[sector]
        metric_mapping = {
            "SCHOOLS_OFFERING": sector_metrics["schools"],
            "TOTAL_COMPLETIONS": sector_metrics["completions"],
            "SCHOOL_CHANGE": sector_metrics["school_change"],
            "COMPLETION_CHANGE": sector_metrics["completion_change"],
            "COMPLETION_PERCENT_CHANGE":
                sector_metrics["completion_percent_change"],
        }
        actual_x = metric_mapping.get(x_metric, x_metric)
        actual_y = metric_mapping.get(y_metric, y_metric)
        actual_size = (
            metric_mapping.get(size_metric, size_metric)
            if size_metric is not None else None
        )

        needed = [actual_x, actual_y]
        if actual_size:
            needed.append(actual_size)
        missing_cols = [col for col in needed if col not in df.columns]
        if missing_cols:
            with plot_output:
                clear_output(wait=True)
                print("The selected metric is unavailable:", missing_cols)
            return

        df[actual_x] = pd.to_numeric(df[actual_x], errors="coerce")
        df[actual_y] = pd.to_numeric(df[actual_y], errors="coerce")
        df = df.dropna(subset=[actual_x, actual_y]).copy()
        if df.empty:
            with plot_output:
                clear_output(wait=True)
                print("No programs match the current filters.")
            return

        if actual_size:
            df[actual_size] = pd.to_numeric(df[actual_size], errors="coerce")
            df = df.dropna(subset=[actual_size]).copy()
            # Marker area represents magnitude, so negative changes remain visible.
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
            width=None,  # Avoid Plotly's default fixed/narrow figure width.
            height=900,
            autosize=True,
            margin=dict(l=45, r=25, t=65, b=45),
            xaxis_title=x_label,
            yaxis_title=y_label,
            legend_title="Degree Type",
        )
        fig.add_hline(y=0, line_width=1, line_dash="dash", line_color="gray")
        fig.add_vline(x=0, line_width=1, line_dash="dash", line_color="gray")

        interactive_fig = go.FigureWidget(
            fig,
            layout=widgets.Layout(
                width="100%",
                min_width="100%",
                height="calc(100vh - 170px)",
                min_height="700px",
            ),
        )

        def handle_point_click(trace, points, selector):
            if not points.point_inds:
                return
            point_data = trace.customdata[points.point_inds[0]]
            show_school_table(
                point_data[0],
                int(point_data[1]),
                str(point_data[2]),
                sector,
            )

        for trace in interactive_fig.data:
            trace.on_click(handle_point_click)

        with plot_output:
            clear_output(wait=True)
            display(interactive_fig)
        with table_output:
            clear_output(wait=True)
            display(HTML(
                "<p><i>Click a point in the chart to see the schools "
                "offering that program.</i></p>"
            ))

    controls = widgets.VBox([
        widgets.HBox(
            [degree_widget, sector_widget],
            layout=widgets.Layout(width="100%", flex_flow="row wrap", align_items="stretch"),
        ),
        widgets.HBox(
            [x_widget, y_widget, size_widget],
            layout=widgets.Layout(width="100%", flex_flow="row wrap", align_items="stretch"),
        ),
    ], layout=widgets.Layout(width="100%", min_width="100%"))
    output = widgets.interactive_output(
        update_plot,
        {
            "degree": degree_widget,
            "sector": sector_widget,
            "x_metric": x_widget,
            "y_metric": y_widget,
            "size_metric": size_widget,
        },
    )

    display(widgets.VBox([
        controls,
        plot_output,
        widgets.HTML("<hr><h2>Program School Details</h2>"),
        table_output,
    ], layout=widgets.Layout(width="100%", min_width="100%", flex="1 1 auto")))
    return output
