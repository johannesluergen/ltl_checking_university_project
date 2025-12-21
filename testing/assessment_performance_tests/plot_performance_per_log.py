if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    # Logs and sizes
    logs = [
        "example.csv",
        "exampleFile.csv",
        "BPIC15_4.xes",
        "Traffic_2008-2013.xes",
        "Detail_Incident_Activity.csv"
    ]

    # Correct runtimes from the tables (seconds)
    filter_times = {
        "Top 3 Variants": [0.103, 0.066, 4.137, 11.396, 33.928],
        "NOT Top 3 Variants": [0.071, 0.071, 4.740, 12.392, 37.463],
        "Top 3 AND Case Size": [0.045, 0.061, 4.412, 12.516, 37.907],
        "NOT(Top 3) AND Case Size": [0.057, 0.085, 5.227, 12.912, 35.628]
    }

    # Assign consistent colors for each filter
    filter_colors = {
        "Top 3 Variants": "tab:blue",
        "NOT Top 3 Variants": "tab:orange",
        "Top 3 AND Case Size": "tab:green",
        "NOT(Top 3) AND Case Size": "tab:red"
    }

    # Formatter to avoid scientific notation
    def format_number(x, pos):
        if x >= 1000:
            return f"{int(x):,}"
        return str(x)

    filter_names = list(filter_times.keys())

    for i, log in enumerate(logs):
        plt.figure(figsize=(6, 4))
        runtimes = [filter_times[f][i] for f in filter_names]

        for j, filter_name in enumerate(filter_names):
            runtime = runtimes[j]
            plt.scatter(j, runtime, color=filter_colors[filter_name])
            plt.annotate(
                filter_name,
                (j, runtime),
                fontsize=8,
                xytext=(4, 4),
                textcoords="offset points"
            )

        plt.xlabel("Filters")
        plt.ylabel("Runtime (seconds)")
        plt.title(log)

        # Custom x-axis labels: one tick per filter
        plt.xticks(range(len(filter_names)), filter_names, rotation=45, ha="right")

        # Auto-adjust y-axis per log
        y_min = min(runtimes) * 0.8
        y_max = max(runtimes) * 1.2
        plt.ylim(y_min, y_max)

        # Use custom tick formatter for y-axis
        plt.gca().yaxis.set_major_formatter(FuncFormatter(format_number))

        # dont like grid lines
        plt.grid(False)

        # plt.legend(fontsize=8) (legend doesnt add anything)

        plt.tight_layout()
        plt.show()