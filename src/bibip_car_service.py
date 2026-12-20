from bisect import insort
from pathlib import Path
from bisect import bisect_left, insort
from pathlib import Path
from typing import TypeVar
from decimal import Decimal

from pydantic import BaseModel
from models import Car, CarFullInfo, CarStatus, Model, ModelSaleStats, Sale

T = TypeVar("T", bound=BaseModel)

class CarService:
    ROW_LENGTH = 500
    LINE_LENGTH = ROW_LENGTH + 1  # строка + \n

    def __init__(self, root_directory_path: str) -> None:
        self.root_directory_path = root_directory_path
        self.root = Path(root_directory_path)

    def _read_index(self, table: str) -> list[tuple[str, int]]:
        path = self.root / f"{table}_index.txt"
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as file:
            rows = (line.rstrip("\n").split(";") for line in file)
            return [(key, int(number)) for key, number in rows]

    def _write_index(self, table: str, index: list[tuple[str, int]]) -> None:
        path = self.root / f"{table}_index.txt"
        with path.open("w", encoding="utf-8", newline="\n") as file:
            file.writelines(f"{key};{number}\n" for key, number in index)

    def _append_row(self, table: str, record: BaseModel) -> int:
        """Дописывает запись в конец файла и возвращает номер строки."""
        data = record.model_dump_json().encode("utf-8")
        if len(data) > self.ROW_LENGTH:
            raise ValueError("Запись не помещается в строку")
        with (self.root / f"{table}.txt").open("ab") as file:
            line_number = file.tell() // self.LINE_LENGTH
            file.write(data.ljust(self.ROW_LENGTH) + b"\n")
        return line_number

    def _add(self, table: str, key: str, record: BaseModel) -> None:
        line_number = self._append_row(table, record)
        index = self._read_index(table)
        insort(index, (key, line_number))
        self._write_index(table, index)

    def _find_line(self, table: str, key: str) -> int | None:
        """Ищет номер строки в файле данных по ключу (бинарный поиск по индексу)."""
        index = self._read_index(table)
        pos = bisect_left(index, (key,))
        if pos < len(index) and index[pos][0] == key:
            return index[pos][1]
        return None

    def _read_row(self, table: str, line_number: int, model: type[T]) -> T:
        with (self.root / f"{table}.txt").open("rb") as file:
            file.seek(line_number * self.LINE_LENGTH)
            return model.model_validate_json(file.read(self.ROW_LENGTH))

    def _write_row(self, table: str, line_number: int, record: BaseModel) -> None:
        data = record.model_dump_json().encode("utf-8")
        if len(data) > self.ROW_LENGTH:
            raise ValueError("Запись не помещается в строку")
        with (self.root / f"{table}.txt").open("r+b") as file:
            file.seek(line_number * self.LINE_LENGTH)
            file.write(data.ljust(self.ROW_LENGTH) + b"\n")

    def _rekey(self, table: str, old_key: str, new_key: str) -> None:
        """Заменяет ключ в индексе, сохраняя номер строки, и держит индекс отсортированным."""
        index = self._read_index(table)
        pos = bisect_left(index, (old_key,))
        _, line_number = index.pop(pos)
        insort(index, (new_key, line_number))
        self._write_index(table, index)

    # Задание 1. Сохранение автомобилей и моделей
    def add_model(self, model: Model) -> Model:
        self._add("models", model.index(), model)
        return model

    # Задание 1. Сохранение автомобилей и моделей
    def add_car(self, car: Car) -> Car:
        self._add("cars", car.index(), car)
        return car

    # Задание 2. Сохранение продаж.
    def sell_car(self, sale: Sale) -> Car:
        line_number = self._find_line("cars", sale.car_vin)
        if line_number is None:
            raise ValueError(f"Автомобиль {sale.car_vin} не найден")

        self._add("sales", sale.index(), sale)

        car = self._read_row("cars", line_number, Car)
        car.status = CarStatus.sold
        self._write_row("cars", line_number, car)
        return car

    # Задание 3. Доступные к продаже
    def get_cars(self, status: CarStatus) -> list[Car]:
        path = self.root / "cars.txt"
        if not path.exists():
            return []

        cars = []
        with path.open("rb") as file:
            for line in file:  # читаем по одной строке, файл целиком в память не грузим
                car = Car.model_validate_json(line)
                if car.status == status:
                    cars.append(car)
        return cars

    # Задание 4. Детальная информация
    def get_car_info(self, vin: str) -> CarFullInfo | None:
        car_line = self._find_line("cars", vin)
        if car_line is None:
            return None
        car = self._read_row("cars", car_line, Car)

        model_line = self._find_line("models", str(car.model))
        if model_line is None:
            return None
        model = self._read_row("models", model_line, Model)

        sales_date = None
        sales_cost = None
        if car.status == CarStatus.sold:
            sale_line = self._find_line("sales", vin)
            if sale_line is not None:
                sale = self._read_row("sales", sale_line, Sale)
                sales_date = sale.sales_date
                sales_cost = sale.cost

        return CarFullInfo(
            vin=car.vin,
            car_model_name=model.name,
            car_model_brand=model.brand,
            price=car.price,
            date_start=car.date_start,
            status=car.status,
            sales_date=sales_date,
            sales_cost=sales_cost,
        )

    # Задание 5. Обновление ключевого поля
    def update_vin(self, vin: str, new_vin: str) -> Car:
        line_number = self._find_line("cars", vin)
        if line_number is None:
            raise ValueError(f"Автомобиль {vin} не найден")
        if self._find_line("cars", new_vin) is not None:
            raise ValueError(f"Автомобиль {new_vin} уже существует")

        car = self._read_row("cars", line_number, Car)
        car.vin = new_vin
        self._write_row("cars", line_number, car)
        self._rekey("cars", vin, new_vin)

        # Если машина уже продана, продажа тоже ссылается на VIN
        sale_line = self._find_line("sales", vin)
        if sale_line is not None:
            sale = self._read_row("sales", sale_line, Sale)
            sale.car_vin = new_vin
            self._write_row("sales", sale_line, sale)
            self._rekey("sales", vin, new_vin)

        return car

    # Задание 6. Удаление продажи
    def revert_sale(self, sales_number: str) -> Car:
        found: tuple[int, Sale] | None = None
        path = self.root / "sales.txt"
        if path.exists():
            with path.open("rb") as file:
                for line_number, line in enumerate(file):
                    sale = Sale.model_validate_json(line)
                    if sale.is_deleted:
                        continue  # удалённые строки при чтении игнорируем
                    if sale.sales_number == sales_number:
                        found = (line_number, sale)
                        break
        if found is None:
            raise ValueError(f"Продажа {sales_number} не найдена")
        sale_line, sale = found

        # Ставим флаг в строке и убираем продажу из индекса
        sale.is_deleted = True
        self._write_row("sales", sale_line, sale)
        sales_index = self._read_index("sales")
        sales_index.remove((sale.car_vin, sale_line))
        self._write_index("sales", sales_index)

        car_line = self._find_line("cars", sale.car_vin)
        if car_line is None:
            raise ValueError(f"Автомобиль {sale.car_vin} не найден")
        car = self._read_row("cars", car_line, Car)
        car.status = CarStatus.available
        self._write_row("cars", car_line, car)
        return car

    # Задание 7. Самые продаваемые модели
    def top_models_by_sales(self) -> list[ModelSaleStats]:
        path = self.root / "sales.txt"
        if not path.exists():
            return []

        cars_index = dict(self._read_index("cars"))  # vin -> номер строки
        sales_count: dict[int, int] = {}  # id модели -> количество продаж
        max_price: dict[int, Decimal] = {}  # id модели -> цена самой дорогой проданной машины

        with path.open("rb") as file:
            for line in file:
                sale = Sale.model_validate_json(line)
                if sale.is_deleted:
                    continue
                car = self._read_row("cars", cars_index[sale.car_vin], Car)
                sales_count[car.model] = sales_count.get(car.model, 0) + 1
                max_price[car.model] = max(max_price.get(car.model, car.price), car.price)

        # Больше продаж — выше; при равенстве — выше дорогая модель
        top_ids = sorted(sales_count, key=lambda m: (-sales_count[m], -max_price[m]))[:3]

        result = []
        for model_id in top_ids:
            model_line = self._find_line("models", str(model_id))
            model = self._read_row("models", model_line, Model)
            result.append(
                ModelSaleStats(
                    car_model_name=model.name,
                    brand=model.brand,
                    sales_number=sales_count[model_id],
                )
            )
        return result
