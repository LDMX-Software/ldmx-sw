"""Module for configuring the EventBuilder producer"""

from LDMX.Framework import Processor, processor


@processor("eventbuilder::EventBuilder", "EventBuilder")
class EventBuilder(Processor):
    """Configuration for the `eventbuilder::EventBuilder` producer.

    Attributes
    ----------
    dat_file : str
        Path to the input raw dat file.
    output_name : str
        Name for the output product placed on the event bus.
    verbose_parse : bool
        Enable verbose parsing output.
    coherence_window_ns : float
        Coherence window in nanoseconds for collecting fragments from the same
        physics event.
    reorder_window_ns : float
        How much later than the coherence window a fragment must be before
        the oldest event is closed, so that fragments arriving out of order
        (contributors interleaved at high trigger rate) still join their
        event. Same units as the RoR timestamps. Default 0.
    min_subsystems : int
        Minimum number of distinct subsystems required within the coherence
        window to assemble an event. Default 2 (e.g. Run 182 has only ts +
        tracker); set higher for runs that read out more subsystems.
    binary_file : str
        Binary event output, empty to disable.
    performance_file : str
        Performance metrics CSV, empty to disable.
    run_header_{int,float,string}_{names,values} : list
        Parameters put into the run header at the start of the run, filled
        with add_run_header (e.g. the per-run detector status).
    """

    dat_file: str = ""
    output_name: str = "PhysicsEventData"
    verbose_parse: bool = True
    coherence_window_ns: float = 5000000.0
    reorder_window_ns: float = 0.0
    min_subsystems: int = 2
    binary_file: str = "events.bin"
    performance_file: str = "event_performance.csv"
    run_header_int_names: list[str] = []
    run_header_int_values: list[int] = []
    run_header_float_names: list[str] = []
    run_header_float_values: list[float] = []
    run_header_string_names: list[str] = []
    run_header_string_values: list[str] = []

    def add_run_header(self, name, value):
        """Put name = value into the run header (int, float or str)"""
        kind = (
            "int"
            if isinstance(value, (bool, int))
            else "float"
            if isinstance(value, float)
            else "string"
        )
        names = f"run_header_{kind}_names"
        values = f"run_header_{kind}_values"
        cast = {"int": int, "float": float, "string": str}[kind]
        # fresh lists, never mutate a default in place
        setattr(self, names, getattr(self, names) + [name])
        setattr(self, values, getattr(self, values) + [cast(value)])


def from_dat_file(
    dat_file,
    output_name="PhysicsEventData",
    verbose_parse=True,
    coherence_window_ns=5000000.0,
    reorder_window_ns=0.0,
    min_subsystems=2,
    instance_name=None,
):
    """Convenience factory to create a configured EventBuilder.

    Example
    -------
    evb = from_dat_file('data.dat')
    p.sequence = [ evb ]
    """
    import os

    if instance_name is None:
        instance_name = f"EventBuilder_{os.path.basename(dat_file)}"
    evb = EventBuilder(instance_name=instance_name)
    evb.dat_file = dat_file
    evb.output_name = output_name
    evb.verbose_parse = verbose_parse
    evb.coherence_window_ns = coherence_window_ns
    evb.reorder_window_ns = reorder_window_ns
    evb.min_subsystems = min_subsystems
    return evb
