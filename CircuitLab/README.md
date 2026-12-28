# Circuit Lab

A local Python desktop editor and time-domain circuit simulator for PHYS 202.

Run from the repository root with Python 3.10 or newer, NumPy, and a
Tk-enabled Python installation:

```sh
python3 CircuitLab/app.py
```

## Build and run a circuit

1. Start with a built-in example, or choose **Blank circuit**.
2. Use **Junction** to place connection points. With **Select / Move**, drag
   junctions to rearrange the schematic. Use **Wire** and click two junctions
   to tie them together at the same voltage. Each wire has its own signed
   current reading. Crossing lines do not create a junction.
3. Choose a component and click its first and second junctions. The selected
   order sets the voltage reference and the positive current direction.
   Enter values in SI units. A source's voltage is first terminal minus
   second terminal. AC sources accept peak amplitude, frequency, phase, and
   DC offset.
4. Use **Switch…** to configure a ganged switch. Each pole has a common
   junction and two throws. Set either throw to **(open)** for on/off behavior.
   All poles change together. An event such as `0.10:B, 0.25:A` selects B at
   0.10 s and A at 0.25 s.
5. Set the duration and number of steps, then click **Analyze**. Pause or
   scrub the playback, and select a branch to see its current trace. A
   switch has one current reading per pole. Animated dots follow the
   conventional-current direction, and the table gives signed amperes.
6. Select a branch on the canvas or in the current table to edit or delete
   it. Select a junction on the canvas to delete it. Use **Delete** or the
   Delete key. Deleting a connected junction prompts you first. It removes
   attached components and disconnects any switch terminals at that junction.
   Editing or deleting a selected switch pole acts on the entire ganged switch.
   Save and reopen circuits as local JSON files.

## Simulation model

The solver uses modified nodal analysis with backward Euler time stepping.
Capacitor voltages and inductor currents start at zero. The first displayed
sample is at the end of the first time step. A DC source is applied for the
entire run. An AC source is evaluated as
`offset + peak × sin(2π × frequency × time + phase)`. Use analysis duration
to see startup transients settle. Increase the number of steps to check
numerical convergence, particularly around fast transients and resonance.

A closed switch uses its specified positive contact resistance. An open
throw carries zero current. Changing the state of an ideal open contact
can produce large calculated voltages in circuits with inductors, since
arcing and parasitic components are absent from the model. Ground
sets the zero-voltage reference. Each disconnected island gets its own
reference internally. Wires enforce exactly zero voltage drop. A closed loop
made solely of ideal wires or voltage sources cannot determine unique
individual branch currents. The solver reports that configuration and you
can remove a redundant wire or model a branch with finite resistance.

Animation speed is scaled for display. Read the trace and current table
for numerical values.
