from pydantic import BaseModel, PrivateAttr, model_validator

from graph_order import order_nodes


class Models(BaseModel):
    dependencies: dict[str, list[str]]
    _order: list[str] = PrivateAttr()

    @model_validator(mode="after")
    def resolve_order(self) -> "Models":
        self._order = order_nodes(self.dependencies)
        return self

    @property
    def order(self) -> str:
        return ",".join(self._order)
