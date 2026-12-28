# Physics 202 - Spring 2026

WebAssign Class Key:
---------------------------
cnu 3504 6619

Textbook:
---------------------------
University Physics – Volume 2 – Chapters 5-16,  OpenStax  
http://www.cnx.org/

Course Information:
---------------------------
Dr. Edward J. Brash

Office: Luter Hall 304

Class Time:  TR 3:00pm-4:15pm

Office Hours: TR 2:00pm-3:00pm, and by appointment online.

Course Goals:
---------------------------
- To learn the fundamental principles and theories of electromagnetism and   electromagnetic phenomena.

- To apply these fundamental principles and theories to solve problems.

- To gain a broad understanding and appreciation of the intellectual
activity that characterizes the history of physics.

Physics Topics:
---------------------------
- Gravity
- Electric Charges and Fields
- Gauss’s Law
- Electric Potential
- Capacitance
- Current and Resistance
- Direct-Current Circuits
- Magnetic Forces and Fields
- Electromagnetic Induction
- Inductance
- Alternating-Current Circuits
- Electromagnetic Waves

LaTeX lecture notes
---------------------------

[Week 1 PDF](output/pdf/PHYS202-Week1.pdf) covers physical models, vectors,
and Newtonian gravity. Edit the [Week 1 source](LectureNotes/Week1/lecture-notes.tex)
and run `latexmk -cd -pdf LectureNotes/phys202.tex` from the repository root
to build the notes with LaTeX and TikZ.

[Week 2 PDF](output/pdf/PHYS202-Week2.pdf) covers gravitational fields,
Kepler's laws, and orbital energy. Edit the [Week 2 source](LectureNotes/Week2/lecture-notes.tex)
and run `latexmk -cd -pdf LectureNotes/phys202-week2.tex` to build it.

[Week 3 PDF](output/pdf/PHYS202-Week3.pdf) covers Coulomb's law, electric
fields, and dipoles. Edit the [Week 3 source](LectureNotes/Week3/lecture-notes.tex)
and run `latexmk -cd -pdf LectureNotes/phys202-week3.tex` to build it.

[Week 4 PDF](output/pdf/PHYS202-Week4.pdf) covers continuous charge distributions,
electric flux, Gauss's law, and electric potential. Edit the
[Week 4 source](LectureNotes/Week4/lecture-notes.tex) and run
`latexmk -cd -pdf LectureNotes/phys202-week4.tex` to build it.

[Week 5 PDF](output/pdf/PHYS202-Week5.pdf) covers Gauss's law,
capacitance, stored energy, and Assignment 4 examples. Edit the
[Week 5 source](LectureNotes/Week5/lecture-notes.tex) and run
`latexmk -cd -pdf LectureNotes/phys202-week5.tex` to build it.

[Week 6 PDF](output/pdf/PHYS202-Week6.pdf) covers capacitor examples,
current, resistance, electrical power, and a one-loop DC circuit. Edit the
[Week 6 source](LectureNotes/Week6/lecture-notes.tex) and run
`latexmk -cd -pdf LectureNotes/phys202-week6.tex` to build it.

[Week 7 PDF](output/pdf/PHYS202-Week7.pdf) covers series and parallel
resistors, mixed networks, and Kirchhoff's rules. Edit the
[Week 7 source](LectureNotes/Week7/lecture-notes.tex) and run
`latexmk -cd -pdf LectureNotes/phys202-week7.tex` to build it.

Example Python codes and notebooks
---------------------------

basic_fit.ipynb

- Read data (in x,y format) from a data file and plot as a scatter plot.

basic_fit.ipynb

- Read data (in x,y format) from a file, fit with a user-defined function, and display fit parameters with uncertainties on a graph.

charge.py / charge.ipynb

- Expert TA Assignment 1 Problem 12:  calculate force due to two lines of caharge, and compare to point charge approximation

charge_splitting.py / charge_splitting.ipynb

- Expert TA Assignment 1 Problem 7:  For a given charge, Qtotal,solve for way of splitting this charge between two point charges, q1 and q2, so as to maximize the electric force. 

linecharge.py / linecharge.ipynb / linechargeintegration.py / linechargeintegration.ipynb

- Expert TA Assignment 2 Problem 7:  A given amount of charge, Q, is distributed evenly over a rod of length, L.  Calculate the total electric field at a point that is a distance, a, from one end of the rod, as a funtion of a.  Compare this to the approximate value calculated by assuming that the charge is a point charge located at the center of the rod.

ramanunjan*.py / ramanujan*.ipynb

- Investigation of Ramanujan's 1914 formula for caluculating pi (for Pi Day 2019). 
