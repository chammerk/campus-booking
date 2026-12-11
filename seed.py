
from sqlalchemy import select
from database import SessionLocal
from models import Role, Building, Room


def seed_database():
    with SessionLocal.begin() as db:

        for name in ["user", "admin"]:
            role = db.scalar(
                select(Role).where(Role.name == name)
            )

            if role is None:
                db.add(Role(name=name))

        buildings = [
            ("Main Building", "Campus Block A"),
            ("Science Building", "Campus Block B")
        ]

        for name, address in buildings:
            building = db.scalar(
                select(Building).where(Building.name == name)
            )

            if building is None:
                db.add(Building(name=name, address=address))

        db.flush()

        main = db.scalar(
            select(Building).where(
                Building.name == "Main Building"
            )
        )

        science = db.scalar(
            select(Building).where(
                Building.name == "Science Building"
            )
        )

        rooms = [
            (main.id, "101", 30),
            (main.id, "102", 25),
            (main.id, "201", 50),
            (science.id, "301", 20),
            (science.id, "302", 40)
        ]

        for building_id, number, capacity in rooms:
            room = db.scalar(
                select(Room).where(
                    Room.building_id == building_id,
                    Room.room_number == number
                )
            )

            if room is None:
                db.add(Room(
                    building_id=building_id,
                    room_number=number,
                    capacity=capacity
                ))

    print("Database seeded successfully")


if __name__ == "__main__":
    seed_database()
