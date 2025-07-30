import os
import csv
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, DefaultDict, Tuple
from collections import defaultdict

from models import Car, CarFullInfo, CarStatus, Model, ModelSaleStats, Sale


class CarService:
    def __init__(self, root_directory_path: str) -> None:
        self.root_directory_path = root_directory_path
        os.makedirs(root_directory_path, exist_ok=True)

        # Инициализация файлов данных
        self.cars_file = os.path.join(root_directory_path, "cars.csv")
        self.models_file = os.path.join(root_directory_path, "models.csv")
        self.sales_file = os.path.join(root_directory_path, "sales.csv")

        # Инициализация файлов индексов
        self.cars_index = os.path.join(root_directory_path, "cars_index.csv")
        self.models_index = os.path.join(
            root_directory_path, "models_index.csv")
        self.sales_index = os.path.join(root_directory_path, "sales_index.csv")

        # Создаем файлы, если они не существуют
        for file in [self.cars_file, self.models_file, self.sales_file,
                     self.cars_index, self.models_index, self.sales_index]:
            if not os.path.exists(file):
                open(file, 'w').close()

    def _read_index(self, index_file: str) -> Dict[str, int]:
        """Чтение индекса из файла"""
        index = {}
        if os.path.getsize(index_file) > 0:
            with open(index_file, 'r') as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) >= 2:
                        index[row[0]] = int(row[1])
        return index

    def _write_index(self, index_file: str, index: Dict[str, int]) -> None:
        """Запись индекса в файл"""
        with open(index_file, 'w', newline='') as f:
            writer = csv.writer(f)
            for key, value in index.items():
                writer.writerow([key, value])

    def _append_to_file(self, file_path: str, data: List[str]) -> int:
        """Добавление строки в файл и возврат номера строки"""
        with open(file_path, 'a', newline='') as f:
            pos = f.tell()
            writer = csv.writer(f)
            writer.writerow(data)
        return pos

    def _get_line(self, file_path: str, pos: int) -> Optional[List[str]]:
        """Получение строки из файла по позиции"""
        with open(file_path, 'r') as f:
            f.seek(pos)
            reader = csv.reader(f)
            try:
                return next(reader)
            except StopIteration:
                return None

    def _update_line(self, file_path: str, pos: int,
                    new_data: List[str]) -> None:
        """Обновление строки в файле"""
        # В CSV файлах сложно обновлять строки на месте,
        # поэтому проще перезаписать весь файл
        # Это неэффективно для больших файлов, но для учебного примера подойдет
        lines = []
        if os.path.getsize(file_path) > 0:
            with open(file_path, 'r') as f:
                reader = csv.reader(f)
                lines = list(reader)

        with open(file_path, 'w', newline='') as f:
            writer = csv.writer(f)
            for i, line in enumerate(lines):
                if i == pos:
                    writer.writerow(new_data)
                else:
                    writer.writerow(line)

    # Задание 1. Сохранение автомобилей и моделей
    def add_model(self, model: Model) -> Model:
        models_index = self._read_index(self.models_index)
        if str(model.id) in models_index:
            raise ValueError(f"Model with id {model.id} already exists")

        pos = self._append_to_file(
            self.models_file, [str(model.id), model.name, model.brand])
        models_index[str(model.id)] = pos
        self._write_index(self.models_index, models_index)
        return model

    def add_car(self, car: Car) -> Car:
        cars_index = self._read_index(self.cars_index)
        if car.vin in cars_index:
            raise ValueError(f"Car with VIN {car.vin} already exists")

        # Проверяем, существует ли модель
        models_index = self._read_index(self.models_index)
        if str(car.model) not in models_index:
            raise ValueError(f"Model with id {car.model} does not exist")

        pos = self._append_to_file(
            self.cars_file,
            [car.vin, str(car.model), str(car.price),
             car.date_start.isoformat(), car.status]
        )
        cars_index[car.vin] = pos
        self._write_index(self.cars_index, cars_index)
        return car

    # Задание 2. Сохранение продаж.
    def sell_car(self, sale: Sale) -> Car:
        # 1. Проверяем существование автомобиля
        cars_index = self._read_index(self.cars_index)
        if sale.car_vin not in cars_index:
            raise ValueError(f"Car with VIN {sale.car_vin} does not exist")

        # 2. Получаем текущие данные автомобиля
        with open(self.cars_file, 'r') as f:
            reader = csv.reader(f)
            cars_data = list(reader)

        car_line = None
        for i, row in enumerate(cars_data):
            if row and row[0] == sale.car_vin:
                car_line = row
                line_pos = i
                break

        if not car_line:
            raise ValueError("Car data not found")

        # 3. Проверяем, что автомобиль еще не продан
        if car_line[4] == CarStatus.sold.value:
            raise ValueError("Car is already sold")

        # 4. Обновляем статус автомобиля
        car_line[4] = CarStatus.sold.value
        cars_data[line_pos] = car_line

        # 5. Перезаписываем файл cars.csv
        with open(self.cars_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerows(cars_data)

        # 6. Добавляем запись о продаже
        sales_index = self._read_index(self.sales_index)
        if sale.sales_number in sales_index:
            raise ValueError(
                f"Sale with number {sale.sales_number} already exists")

        with open(self.sales_file, 'a', newline='') as f:
            writer = csv.writer(f)
            pos = f.tell()
            writer.writerow([
                sale.sales_number,
                sale.car_vin,
                str(sale.cost),
                sale.sales_date.isoformat()
            ])

        # 7. Обновляем индекс продаж
        sales_index[sale.sales_number] = pos
        self._write_index(self.sales_index, sales_index)

        return Car(
            vin=car_line[0],
            model=int(car_line[1]),
            price=Decimal(car_line[2]),
            date_start=datetime.fromisoformat(car_line[3]),
            status=CarStatus(car_line[4])
        )

    # Задание 3. Доступные к продаже
    def get_cars(self, status: CarStatus) -> List[Car]:
        cars_index = self._read_index(self.cars_index)
        result = []

        for vin, pos in cars_index.items():
            car_data = self._get_line(self.cars_file, pos)
            if not car_data:
                continue

            car_status = CarStatus(car_data[4])
            if car_status == status:
                result.append(Car(
                    vin=car_data[0],
                    model=int(car_data[1]),
                    price=Decimal(car_data[2]),
                    date_start=datetime.fromisoformat(car_data[3]),
                    status=car_status
                ))

        return result

    # Задание 4. Детальная информация
    def get_car_info(self, vin: str) -> Optional[CarFullInfo]:
        # Получаем данные автомобиля
        cars_index = self._read_index(self.cars_index)
        if vin not in cars_index:
            return None

        car_data = self._get_line(self.cars_file, cars_index[vin])
        if not car_data:
            return None

        # Получаем данные модели
        model_id = car_data[1]
        models_index = self._read_index(self.models_index)
        if model_id not in models_index:
            return None

        model_data = self._get_line(self.models_file, models_index[model_id])
        if not model_data:
            return None

        # Проверяем, есть ли данные о продаже
        sales_date = None
        sales_cost = None

        # Ищем продажу по VIN (неэффективно, но в реальной БД был бы индекс)
        if os.path.getsize(self.sales_file) > 0:
            with open(self.sales_file, 'r') as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) >= 2 and row[1] == vin:
                        sales_date = datetime.fromisoformat(row[3])
                        sales_cost = Decimal(row[2])
                        break

        return CarFullInfo(
            vin=car_data[0],
            car_model_name=model_data[1],
            car_model_brand=model_data[2],
            price=Decimal(car_data[2]),
            date_start=datetime.fromisoformat(car_data[3]),
            status=CarStatus(car_data[4]),
            sales_date=sales_date,
            sales_cost=sales_cost
        )

    # Задание 5. Обновление ключевого поля
    def update_vin(self, vin: str, new_vin: str) -> Car:
        cars_index = self._read_index(self.cars_index)
        if vin not in cars_index:
            raise ValueError(f"Car with VIN {vin} does not exist")
        if new_vin in cars_index:
            raise ValueError(f"Car with VIN {new_vin} already exists")

        # Обновляем данные автомобиля
        car_data = self._get_line(self.cars_file, cars_index[vin])
        if not car_data:
            raise ValueError("Car data corrupted")

        new_car_data = car_data.copy()
        new_car_data[0] = new_vin
        self._update_line(self.cars_file, cars_index[vin], new_car_data)

        # Обновляем индекс
        pos = cars_index.pop(vin)
        cars_index[new_vin] = pos
        self._write_index(self.cars_index, cars_index)

        # Обновляем продажи, если они есть
        updated_sales = False

        if os.path.getsize(self.sales_file) > 0:
            with open(self.sales_file, 'r') as f:
                sales_data = list(csv.reader(f))

            for i, sale in enumerate(sales_data):
                if len(sale) >= 2 and sale[1] == vin:
                    sales_data[i][1] = new_vin
                    updated_sales = True

            if updated_sales:
                with open(self.sales_file, 'w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerows(sales_data)

        return Car(
            vin=new_car_data[0],
            model=int(new_car_data[1]),
            price=Decimal(new_car_data[2]),
            date_start=datetime.fromisoformat(new_car_data[3]),
            status=CarStatus(new_car_data[4])
        )

    # Задание 6. Удаление продажи
    def revert_sale(self, sales_number: str) -> Car:
        sales_index = self._read_index(self.sales_index)
        if sales_number not in sales_index:
            raise ValueError(f"Sale with number {sales_number} does not exist")

        # Получаем данные о продаже
        sale_data = self._get_line(self.sales_file, sales_index[sales_number])
        if not sale_data or len(sale_data) < 2:
            raise ValueError("Sale data corrupted")

        vin = sale_data[1]

        # Проверяем, существует ли автомобиль
        cars_index = self._read_index(self.cars_index)
        if vin not in cars_index:
            raise ValueError(f"Car with VIN {vin} does not exist")

        # Обновляем статус автомобиля на available
        car_data = self._get_line(self.cars_file, cars_index[vin])
        if not car_data:
            raise ValueError("Car data corrupted")

        new_car_data = car_data.copy()
        new_car_data[4] = CarStatus.available
        self._update_line(self.cars_file, cars_index[vin], new_car_data)

        # Удаляем запись о продаже
        if os.path.getsize(self.sales_file) > 0:
            with open(self.sales_file, 'r') as f:
                sales_data = [row for row in csv.reader(
                    f) if row[0] != sales_number]

            with open(self.sales_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(sales_data)

        # Обновляем индекс продаж
        sales_index.pop(sales_number)
        self._write_index(self.sales_index, sales_index)

        return Car(
            vin=new_car_data[0],
            model=int(new_car_data[1]),
            price=Decimal(new_car_data[2]),
            date_start=datetime.fromisoformat(new_car_data[3]),
            status=CarStatus(new_car_data[4])
        )

    # Задание 7. Самые продаваемые модели
    def top_models_by_sales(self) -> List[ModelSaleStats]:
        # Собираем статистику по продажам
        model_stats: DefaultDict[str, int] = defaultdict(int)
        model_info: Dict[str, Tuple[str, str]] = {}

        # 1. Сначала собираем информацию о моделях
        with open(self.models_file, 'r') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 3:
                    model_info[row[0]] = (row[1], row[2])  # (name, brand)

        # 2. Собираем информацию об автомобилях
        vin_to_model: Dict[str, str] = {}
        with open(self.cars_file, 'r') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 2:
                    vin_to_model[row[0]] = row[1]  # vin -> model_id

        # 3. Анализируем продажи
        with open(self.sales_file, 'r') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 2:
                    vin = row[1]
                    if vin in vin_to_model:
                        model_id = vin_to_model[vin]
                        model_stats[model_id] += 1

        # 4. Формируем результат
        result = []
        for model_id, count in model_stats.items():
            if model_id in model_info:
                name, brand = model_info[model_id]
                result.append(ModelSaleStats(
                    car_model_name=name,
                    brand=brand,
                    sales_number=count
                ))

        # 5. Сортируем по количеству продаж (по убыванию) и возвращаем топ-3
        result.sort(key=lambda x: (-x.sales_number, x.car_model_name))
        return result[:3]
