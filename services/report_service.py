
from pathlib import Path
from datetime import datetime, date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
    KeepTogether,
)

from utils.exceptions import ReportGenerationException


class WeatherReportService:

    def __init__(self):
        self.styles = getSampleStyleSheet()

        self.title_style = ParagraphStyle(
            "ReportTitle",
            parent=self.styles["Title"],
            fontSize=22,
            alignment=TA_CENTER,
            spaceAfter=12,
        )

        self.heading_style = ParagraphStyle(
            "SectionHeading",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceBefore=12,
            spaceAfter=8,
            textColor=colors.HexColor("#1F4E79"),
        )

        self.normal_style = ParagraphStyle(
            "ReportNormal",
            parent=self.styles["Normal"],
            fontSize=9,
            leading=14,
        )

        self.chart_title_style = ParagraphStyle(
            "ChartTitle",
            parent=self.styles["Heading3"],
            fontSize=10,
            alignment=TA_CENTER,
            spaceAfter=5,
        )

    @staticmethod
    def _format_value(value, suffix=""):
        if value is None:
            return "N/A"

        try:
            if value != value:  # NaN check
                return "N/A"
        except TypeError:
            return "N/A"

        if isinstance(value, float):
            return f"{value:.2f}{suffix}"

        return f"{value}{suffix}"

    @staticmethod
    def _format_date(value):
        if isinstance(value, (date, datetime)):
            return value.strftime("%d %b %Y")

        return str(value)

    def _build_summary_table(self, stats):
        metrics = [
            ["Metric", "Value"],
            [
                "Average Temperature",
                self._format_value(
                    stats.get("average_temperature"), " °C"
                ),
            ],
            [
                "Maximum Temperature",
                self._format_value(
                    stats.get("maximum_temperature"), " °C"
                ),
            ],
            [
                "Minimum Temperature",
                self._format_value(
                    stats.get("minimum_temperature"), " °C"
                ),
            ],
            [
                "Average Humidity",
                self._format_value(
                    stats.get("average_humidity"), "%"
                ),
            ],
            [
                "Total Precipitation",
                self._format_value(
                    stats.get("total_rainfall"), " mm"
                ),
            ],
            [
                "Maximum Daily Precipitation",
                self._format_value(
                    stats.get("maximum_daily_rainfall"), " mm"
                ),
            ],
            [
                "Rainy Days",
                self._format_value(stats.get("rainy_days")),
            ],
            [
                "Temperature Trend",
                str(stats.get("temperature_trend", "N/A")),
            ],
            [
                "Rainfall Trend",
                str(stats.get("rainfall_trend", "N/A")),
            ],
            [
                "Data Completeness",
                self._format_value(
                    stats.get("data_completeness"), "%"
                ),
            ],
            [
                "Total Records",
                self._format_value(stats.get("total_records")),
            ],
        ]

        table = Table(metrics, colWidths=[3.4 * inch, 3.4 * inch])

        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#1F4E79")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#F2F5F8")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ])
        )

        return table

    
    def _build_chart_flowables(self, chart_paths):
        chart_titles = {
            "temperature_trends": "Daily Maximum and Minimum Temperature",
            "daily_rainfall": "Daily Precipitation",
            "daily_humidity": "Daily Humidity Variation",
            "temperature_rainfall_relationship": "Temperature vs Precipitation",
            "weather_heatmap": "Weather Conditions Heatmap",
        }

        elements = []

        max_width = 6.8 * inch
        max_height = 3.1 * inch

        for key, title in chart_titles.items():

            path = Path(chart_paths[key])

            if not path.exists():
                raise FileNotFoundError(
                    f"Chart file not found: {path}"
                )

            # Load image and get its original dimensions.
            chart = Image(str(path))

            if chart.imageWidth <= 0 or chart.imageHeight <= 0:
                raise ValueError(f"Invalid chart dimensions: {path}")

            # Calculate scaling factor while preserving aspect ratio.
            scale = min(
                max_width / chart.imageWidth,
                max_height / chart.imageHeight,
                1.0,
            )

            # Apply scaled dimensions.
            chart.drawWidth = chart.imageWidth * scale
            chart.drawHeight = chart.imageHeight * scale

            elements.append(
                Paragraph(title, self.chart_title_style)
            )

            elements.append(chart)
            elements.append(Spacer(1, 18))

        return elements


    def _build_cleaning_summary(self, cleaning_summary):
        if not cleaning_summary:
            return []

        elements = [
            Paragraph("Data Quality Summary", self.heading_style)
        ]

        rows = [["Cleaning Operation", "Records"]]

        labels = {
            "original_records": "Original Records",
            "invalid_dates_removed": "Invalid Dates Removed",
            "exact_duplicates_removed": "Exact Duplicates Removed",
            "conflicting_duplicate_rows": "Conflicting Duplicate Rows",
            "empty_rows_removed": "Empty Rows Removed",
            "final_records": "Final Records",
        }

        for key, label in labels.items():
            if key in cleaning_summary:
                rows.append([label, str(cleaning_summary[key])])

        table = Table(rows, colWidths=[3.4 * inch, 3.4 * inch])

        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#1F4E79")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 7),
            ])
        )

        elements.append(table)
        return elements

    @staticmethod
    def _add_page_number(canvas, doc):
        canvas.saveState()

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)

        canvas.drawString(
            40,
            25,
            "FlexNfab Weather Analytics",
        )

        canvas.drawRightString(
            A4[0] - 40,
            25,
            f"Page {doc.page}",
        )

        canvas.restoreState()

    def generate_pdf(
        self,
        city_name,
        country,
        start_date,
        end_date,
        stats,
        observations,
        chart_paths,
        data_source,
        output_path="reports/weather_report.pdf",
        cleaning_summary=None,
    ):
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            # Validate that all five chart paths are supplied.
            required_charts = {
                "temperature_trends",
                "daily_rainfall",
                "daily_humidity",
                "temperature_rainfall_relationship",
                "weather_heatmap",
            }

            if not required_charts.issubset(chart_paths):
                raise ValueError("One or more chart paths are missing.")

            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=40,
                leftMargin=40,
                topMargin=40,
                bottomMargin=45,
                title=f"Weather Report - {city_name}",
                author="FlexNfab Weather Analytics",
            )

            story = []

            # Report heading
            story.append(
                Paragraph(
                    "Historical Weather Analytics Report",
                    self.title_style,
                )
            )

            story.append(Spacer(1, 10))

            # City and report information
            report_info = [
                ["City", escape(str(city_name))],
                ["Country", escape(str(country or "N/A"))],
                ["Date Range",
                 f"{self._format_date(start_date)} to "
                 f"{self._format_date(end_date)}"],
                ["Report Generated",
                 datetime.now().strftime("%d %b %Y, %I:%M %p")],
                ["Weather Data Source", escape(str(data_source))],
            ]

            info_table = Table(
                report_info,
                colWidths=[2 * inch, 4.8 * inch],
            )

            info_table.setStyle(
                TableStyle([
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1),
                     colors.HexColor("#EAF0F6")),
                    ("PADDING", (0, 0), (-1, -1), 7),
                ])
            )

            story.append(info_table)

            # Analytics summary
            story.append(
                Paragraph("Weather Summary", self.heading_style)
            )

            story.append(self._build_summary_table(stats))

            # Observations
            story.append(
                Paragraph("Key Observations", self.heading_style)
            )

            if observations:
                for observation in observations:
                    story.append(
                        Paragraph(
                            f"&bull; {escape(str(observation))}",
                            self.normal_style,
                        )
                    )
                    story.append(Spacer(1, 4))
            else:
                story.append(
                    Paragraph(
                        "No observations available.",
                        self.normal_style,
                    )
                )

            # Data quality
            story.extend(
                self._build_cleaning_summary(cleaning_summary)
            )

            # Charts
            story.append(PageBreak())

            story.append(
                Paragraph("Weather Visualizations", self.title_style)
            )

            story.append(
                Paragraph(
                    "The following charts summarize historical "
                    "weather conditions for the selected period.",
                    self.normal_style,
                )
            )

            story.append(Spacer(1, 15))
            story.extend(self._build_chart_flowables(chart_paths))

            doc.build(
                story,
                onFirstPage=self._add_page_number,
                onLaterPages=self._add_page_number,
            )

            if not output_path.exists() or output_path.stat().st_size == 0:
                raise RuntimeError("PDF generation produced an empty file.")

            return str(output_path)

        except Exception as exc:
            if isinstance(exc, ReportGenerationException):
                raise

            raise ReportGenerationException(
                f"Failed to generate weather report: {exc}"
            ) from exc
