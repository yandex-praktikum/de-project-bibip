from models import Car, CarFullInfo, CarStatus, Model, ModelSaleStats, Sale
from pathlib import Path
import os
from decimal import Decimal
from datetime import datetime


class CarService:
    LINE_LENGTH = 500

    def __init__(self, root_directory_path: str):
        self.root_directory_path = root_directory_path
        Path(self.root_directory_path).mkdir(parents=True, exist_ok=True)
        self.car_file = os.path.join(self.root_directory_path , 'cars.txt')
        self.car_index = os.path.join(self.root_directory_path , 'cars_index.txt')
        self.model_file = os.path.join(self.root_directory_path , 'models.txt')
        self.model_index = os.path.join(self.root_directory_path , 'models_index.txt')
        self.sale_file = os.path.join(self.root_directory_path , 'sales.txt')
        self.sale_index = os.path.join(self.root_directory_path , 'sales_index.txt')

        self.count_index_model = self.count(self.model_index)
        self.count_index_car = self.count(self.car_index)
        self.count_index_sale = self.count(self.sale_index)

    def count(self, path):
        if os.path.exists(path):
            with open(path) as f:
                return sum(1 for _ in f)
        return 0

    def find_idx(self, path):
        res = {}
        if not os.path.exists(path):
            return res
        with open(path) as f:
            for line in f:
                key, num = line.strip().split(',')
                res[key] = int(num) - 1
        return res

    def read_line(self, path, line_number):
        with open(path) as f:
            f.seek(line_number * (self.LINE_LENGTH + 1))
            return f.read(self.LINE_LENGTH).rstrip()

    def write_line(self, path, line_number, line):
        with open(path, "r+") as f:
            f.seek(line_number * (self.LINE_LENGTH + 1))
            f.write(line)

    # Задание 1. Сохранение автомобилей и моделей
    def add_model(self, model: Model) -> None:
        with open(self.model_file, 'a') as f_model, \
             open(self.model_index, 'a') as f_index:
            line = f'{model.id},{model.name},{model.brand}'.ljust(self.LINE_LENGTH)
            f_model.write(line + '\n')
            self.count_index_model += 1
            f_index.write(f'{model.id},{self.count_index_model}\n')

    # Задание 1. Сохранение автомобилей и моделей
    def add_car(self, car: Car) -> None:
        with open(self.car_file, 'a') as f_car, \
             open(self.car_index, 'a') as f_index:
            date_str = car.date_start.isoformat()
            line = f'{car.vin},{car.model},{car.price},{date_str},{car.status.value}'.ljust(self.LINE_LENGTH)
            f_car.write(line + '\n')
            self.count_index_car += 1
            f_index.write(f'{car.vin},{self.count_index_car}\n')

    # Задание 2. Сохранение продаж.
    def sell_car(self, sale: Sale) -> None:
        with open(self.sale_file, 'a') as f_sales, \
             open(self.sale_index, 'a') as f_index:
            line = f'{sale.sales_number},{sale.car_vin},{sale.sales_date.isoformat()},{sale.cost}'.ljust(self.LINE_LENGTH)
            f_sales.write(line + '\n')
            self.count_index_sale += 1
            f_index.write(f'{sale.sales_number},{self.count_index_sale}\n')

        cars_idx = self.find_idx(self.car_index)
        note_num = cars_idx[sale.car_vin]
        note = self.read_line(self.car_file, note_num)
        parts = note.split(',')
        parts[4] = CarStatus.sold
        nn = ','.join(parts).ljust(self.LINE_LENGTH)
        self.write_line(self.car_file, note_num, nn)

    # Задание 3. Доступные к продаже
    def get_cars(self, status: CarStatus) -> list[Car]:
        res = []
        for vin, idx in self.find_idx(self.car_index).items():
            note = self.read_line(self.car_file, idx)
            parts = note.split(',')
            if parts[4] == CarStatus.available:
                res.append(Car(
                    vin=parts[0].strip(),
                    model=int(parts[1]),
                    price=Decimal(parts[2]),
                    date_start=datetime.fromisoformat(parts[3]),
                    status=CarStatus(parts[4])
                ))
        return res

    # Задание 4. Детальная информация
    def get_car_info(self, vin: str) -> CarFullInfo | None:
        cars_idx = self.find_idx(self.car_index)
        if vin not in cars_idx:
            return None
        note = self.read_line(self.car_file, cars_idx[vin])
        parts = note.split(',')
        car_model_id = int(parts[1])

        models_idx = self.find_idx(self.model_index)
        model_line = self.read_line(self.model_file, models_idx[str(car_model_id)])
        model_parts = model_line.split(',')

        sale_date = None
        sale_cost = None
        for _, note_num in self.find_idx(self.sale_index).items():
            sale_line = self.read_line(self.sale_file, note_num)
            sale_parts = sale_line.split(',')
            if sale_parts[1] == vin and not sale_parts[0].startswith('deleted'):
                sale_date = datetime.fromisoformat(sale_parts[2])
                sale_cost = Decimal(sale_parts[3])
                break

        return CarFullInfo(
            vin=parts[0],
            car_model_name=model_parts[1],
            car_model_brand=model_parts[2],
            price=Decimal(parts[2]),
            date_start=datetime.fromisoformat(parts[3]),
            status=CarStatus(parts[4]),
            sales_date=sale_date,
            sales_cost=sale_cost
        )

    # Задание 5. Обновление ключевого поля
    def update_vin(self, vin: str, new_vin: str) -> Car:
        idx = self.find_idx(self.car_index)
        note_num = idx[vin]
        note = self.read_line(self.car_file, note_num)
        parts = note.split(',')
        parts[0] = new_vin
        self.write_line(self.car_file, note_num, ','.join(parts).ljust(self.LINE_LENGTH))

        del idx[vin]
        idx[new_vin] = note_num
        sorted_items = sorted(idx.items())
        with open(self.car_index, 'w') as f:
            for key, note_num in sorted_items:
                f.write(f'{key},{note_num + 1}\n')
        return Car(
            vin=new_vin,
            model=int(parts[1]),
            price=Decimal(parts[2]),
            date_start=datetime.fromisoformat(parts[3]),
            status=CarStatus(parts[4])
        )

    # Задание 6. Удаление продажи
    def revert_sale(self, sales_number: str) -> Car:
        sales_idx = self.find_idx(self.sale_index)
        note_num = sales_idx[sales_number]
        sale_note = self.read_line(self.sale_file, note_num)
        self.write_line(self.sale_file, note_num, f'deleted,{sale_note}'.ljust(self.LINE_LENGTH))

        vin = sale_note.split(',')[1]
        cars_idx = self.find_idx(self.car_index)
        note_num = cars_idx[vin]
        car_note = self.read_line(self.car_file, note_num)
        parts = car_note.split(',')
        parts[4] = CarStatus.available
        self.write_line(self.car_file, note_num, ','.join(parts).ljust(self.LINE_LENGTH))

        return Car(
            vin=parts[0],
            model=int(parts[1]),
            price=Decimal(parts[2]),
            date_start=datetime.fromisoformat(parts[3]),
            status=CarStatus(parts[4])
        )

    # Задание 7. Самые продаваемые модели
    def top_models_by_sales(self) -> list[ModelSaleStats]:
        model_count = {}
        cars_idx = self.find_idx(self.car_index)

        for _, note_num in self.find_idx(self.sale_index).items():
            sale_note = self.read_line(self.sale_file, note_num)
            if sale_note.startswith('deleted'):
                continue
            vin = sale_note.split(',')[1]
            car_note = self.read_line(self.car_file, cars_idx[vin])
            model_id = int(car_note.split(',')[1])
            model_count[model_id] = model_count.get(model_id, 0) + 1

        top_models = sorted(model_count.items(), key=lambda x: -x[1])[:3]
        res = []
        models_idx = self.find_idx(self.model_index)
        for model_id, count in top_models:
            model_line = self.read_line(self.model_file, models_idx[str(model_id)])
            parts = model_line.split(',')
            res.append(ModelSaleStats(car_model_name=parts[1], brand=parts[2], sales_number=count))
        return res
