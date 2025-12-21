if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter, FixedLocator

    # Logs and sizes
    logs = [
        "example.csv",
        "exampleFile.csv",
        "BPIC15_4.xes",
        "Traffic_2008-2013.xes",
        "Detail_Incident_Activity.csv"
    ]

    sizes = [19, 70, 47293, 138877, 466737]

    # Correct runtimes from the tables (seconds)
    filter_times = {
        "Top 3 Variants": [0.103, 0.066, 4.137, 11.396, 33.928],
        "NOT Top 3 Variants": [0.071, 0.071, 4.740, 12.392, 37.463],
        "Top 3 AND Case Size": [0.045, 0.061, 4.412, 12.516, 37.907],
        "NOT(Top 3) AND Case Size": [0.057, 0.085, 5.227, 12.912, 35.628]
    }

    # Assign consistent colors for each log
    colors = ["tab:blue", "tab:orange", "tab:green", "tab:red", "tab:purple"]

    # Formatter to avoid scientific notation
    def format_number(x, pos):
        if x >= 1000:
            return f"{int(x):,}"
        return str(x)

    for filter_name, times in filter_times.items():
        plt.figure(figsize=(6, 4))
        for i, log in enumerate(logs):
            plt.scatter(sizes[i], times[i], color=colors[i], label=log)
            plt.annotate(
                log,
                (sizes[i], times[i]),
                fontsize=8,
                xytext=(4, 4),
                textcoords="offset points"
            )

        plt.xlabel("Number of events")
        plt.ylabel("Runtime (seconds)")
        plt.title(filter_name)

        plt.xscale("log")
        plt.yscale("log")

        # Use custom tick formatter
        plt.gca().xaxis.set_major_formatter(FuncFormatter(format_number))
        plt.gca().yaxis.set_major_formatter(FuncFormatter(format_number))
        plt.gca().yaxis.set_major_locator(FixedLocator([0.1, 1, 5, 10, 20, 30, 40]))

        # dont like grid lines
        plt.grid(False)

        # plt.legend(fontsize=8) (legend doesnt add anything)

        plt.tight_layout()
        plt.show()