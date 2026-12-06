"""imagenes (feature 064): the only module that loads the multimodal model (SigLIP 2), which puts texts and images in
the same space of vectors. It keeps in data the pictures of each course that the team puts in a folder per course
(data/imagenes/<COURSE>/), each one with its vector, and turns texts or images into vectors for whoever searches
(consultas). It only talks to data."""
