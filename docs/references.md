# References

## Learning resources

1. W3Schools. Python Tutorial.
   https://www.w3schools.com/python/
   
   Learning resource used for Python syntax and programming fundamentals.

2. Accenture. AI Engineering Bootcamp. Course materials and practical exercises.
   
   Learning experience supporting the project's AI development background.
   The completion certificate was pending issuance when this reference was recorded.
   Participant profile, provided for additional context:
   https://www.linkedin.com/in/thomasaraujo/

## Technical documentation

The following references document the libraries and APIs used in the
implementation. They are supporting technical references, not a record
of individual pages consulted during development.

3. Python Software Foundation. tkinter — Python interface to Tcl/Tk.
   https://docs.python.org/3.12/library/tkinter.html
   
   Desktop interface, widgets and event-driven interaction.

4. Python Software Foundation. concurrent.futures — Launching parallel tasks.
   https://docs.python.org/3.12/library/concurrent.futures.html
   
   ThreadPoolExecutor used for background inference during sorting.

5. PyTorch. Documentation.
   https://docs.pytorch.org/docs/stable/
   
   Convolutional neural networks, tensor operations, model training,
   BCEWithLogitsLoss, Adam, checkpoint loading and inference.

6. NumPy. Documentation.
   https://numpy.org/doc/
   
   Image array conversion and float32 preprocessing.

7. Pillow. Documentation.
   https://pillow.readthedocs.io/en/stable/
   
   Image loading, RGB conversion, preview resizing and Tkinter image display.

8. Python Software Foundation. unittest — Unit testing framework.
   https://docs.python.org/3.12/library/unittest.html
   
   Automated verification of controller states, counters and fault recovery.

## Dataset reference

9. angelolmg. TILDA 400 — 64x64 patches. Kaggle.
   https://www.kaggle.com/datasets/angelolmg/tilda-400-64x64-patches

This distribution is recorded as the source in the project's dataset
preparation documentation. It is also listed in the assignment slides.

The local collection contains 25,600 patches of size 64x64, retaining
the original class folders and filenames.

The exact distribution version, license, patch-generation procedure and
interpretation of filename-based source groups still require verification.

See [dataset documentation](dataset.md).

## Reference scope

Library documentation supports the implementation choices; it does not
validate the classifier's performance. Reported metrics come from this
project's saved evaluation results.

Documentation links labelled "stable" may describe versions different
from the recorded development environment. See
[environment details](environment.md).