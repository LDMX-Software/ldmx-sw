"""SimpleCSVTableProvider

Specialization of ConditionsObjectProvider for simple tables indexed by detid
"""

from LDMX.Framework import (
    ConditionsObjectProvider,
    conditions_object_provider,
    parameter_set,
)


CONDITIONS_DATA = (
    "https://raw.githubusercontent.com/LDMX-Software/conditions-data/refs/heads/main/"
)
"""main of the conditions-data repository, base URL of relative entries"""


@parameter_set
class SimpleCSVTableEntry:
    """One entry in the providing table

    This defines an "entry" in the table provider corresponding
    to a certain Interval Of Validity (IOV). The entry can be
    be valid between two run number, over all time, only for MC,
    only for Data, or for both. The entry is retrieved from a
    URL location.

    Parameters
    ----------
    url : str
        URL to download the table entry from
    first_run: int
        first run number (inclusive) the entry is valid for
    last_run: int
        last run number (inclusive) the entry is valid for
    run_type: str
        data (real), mc (simulation), or any (both)
    values: list[float|int]
        values for each of the columns hardcoded instead of read from a file
    """

    url: str
    first_run: int = -1
    last_run: int = -1
    run_type: str = "any"
    values: list[float | int] = []


@conditions_object_provider(
    "UNDEFINED", "conditions::SimpleCSVTableProvider", "Conditions"
)
class SimpleCSVTableProvider(ConditionsObjectProvider):
    """Provides a uniform table of a specific type

    Parametrs
    ---------
    obj_name : str
        Name of object that this provider provides
        (e.g. EcalGains)
    data_type : str
        Name of type of data stored in this table
        (e.g. "int" or "double")
    columns : list of str
        List of column names for this table
    conditions_base_url : str
        Base location for URLs, filling the LDMX_CONDITION_BASEURL parameter
        inside any table's URL
    entries_url : str
        URL to a CSV table mapping tables to specific intervals of validity.  Optional.
    """

    obj_name: str
    data_type: str
    columns: list[str]
    conditions_base_url: str = ""
    entries_url: str = ""
    entries: list[SimpleCSVTableEntry] = []

    def __post_init__(self):
        self.object_name = self.obj_name

    def valid_forever(self, url):
        """Add an entry to this provider that is valid
        forever and for all run types (data or MC)

        Parameters
        ----------
        url : str
            Location to download the table from
        """

        self.entries.append(SimpleCSVTableEntry(url=url))

    def valid_for_runs(self, url, first_run, last_run):
        """Add an entry to this provider that is valid
        between the input run numbers

        Parameters
        ----------
        url : str
            Location to download the table from
        first_run : int
            First run number that this entry is valid for
        last_run : int
            Last run number that this entry is valid for
        """
        self.entries.append(
            SimpleCSVTableEntry(url=url, first_run=first_run, last_run=last_run)
        )

    def valid_for_all_rows(self, values):
        """Define a value to use for all rows instead of
        downloading the table from a URL

        Parameters
        ----------
        values : list
            A value for each column to use for all rows
        """

        self.entries.append(SimpleCSVTableEntry(url="python:", values=values))


def simple_csv_double_table_provider(obj_name, columns):
    """Factory for a SimpleCSVTableProvider for tables of doubles"""
    return SimpleCSVTableProvider(
        obj_name=obj_name, data_type="double", columns=columns
    )


def simple_csv_integer_table_provider(obj_name, columns):
    """Factory for a SimpleCSVTableProvider for tables of integers"""
    return SimpleCSVTableProvider(obj_name=obj_name, data_type="int", columns=columns)


def read_table(entries_url, run, base_url="", is_data=True):
    """Rows of the table valid for a run, outside fire (e.g. analysis scripts)

    Same rules as SimpleCSVTableProvider with an index CSV: the first index row
    whose run range (-1 = open) and RUNTYPE cover the run, URLs without
    "://" get base_url prepended.

    Parameters
    ----------
    entries_url : str
        index CSV (FIRST_RUN, LAST_RUN, RUNTYPE, URL)
    run : int
        run number
    base_url : str
        conditions base URL, e.g. https://... or file:///path/
    is_data : bool
        data (RUNTYPE DATA or ANY) or simulation (MC or ANY)

    Returns
    -------
    dict
        raw detector ID -> {column: value}, empty if no entry covers the run
    """
    import csv
    import io
    import urllib.request

    def fetch(url):
        if "://" not in url:
            url = base_url + url
        with urllib.request.urlopen(url) as f:
            text = f.read().decode()
        return csv.DictReader(
            io.StringIO(
                "\n".join(
                    line for line in text.splitlines() if not line.startswith("#")
                )
            )
        )

    def number(v):
        try:
            return int(v, 0)
        except ValueError:
            return float(v)

    for e in fetch(entries_url):
        e = {k.upper(): v for k, v in e.items()}
        first, last = int(e["FIRST_RUN"]), int(e["LAST_RUN"])
        if (first >= 0 and run < first) or (last >= 0 and run > last):
            continue
        if e["RUNTYPE"].upper() == ("MC" if is_data else "DATA"):
            continue
        return {
            int(r.pop("DetID"), 0): {k: number(v) for k, v in r.items()}
            for r in fetch(e["URL"])
        }
    return {}
