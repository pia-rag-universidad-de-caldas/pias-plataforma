"""imagenes adapters: implementations of the models ports. The only package that uses httpx, pathlib, torch,
transformers and pillow.

data/ (the ports over data, the only module imagenes talks to); session.py puts them together; local_folders.py is
the folder of the pictures on disk; siglip_encoder.py is the multimodal model itself.
"""

from .data import GraphRunStore, HttpCourseSource, HttpImageStore
from .local_folders import LocalFolders, project_folder
from .session import HttpSession
from .siglip_encoder import MISSING, SiglipEncoder

__all__ = [
    "MISSING",
    "GraphRunStore",
    "HttpCourseSource",
    "HttpImageStore",
    "HttpSession",
    "LocalFolders",
    "SiglipEncoder",
    "project_folder",
]
