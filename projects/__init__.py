from projects.fpc_life.project_gui import FpcLifeAdapter
from projects.gui_studio.project_gui import GuiStudioAdapter

ADAPTERS = [GuiStudioAdapter(), FpcLifeAdapter()]

__all__ = ["ADAPTERS", "GuiStudioAdapter", "FpcLifeAdapter"]
