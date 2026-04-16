from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import tkinter as tk
from tkinter import ttk


@dataclass(frozen=True)
class AdapterDescriptor:
    key: str
    title: str
    summary: str


class ProjectAdapter(Protocol):
    descriptor: AdapterDescriptor

    def build(self, parent: ttk.Frame) -> ttk.Frame:
        ...

