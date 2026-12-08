"""Vypíše 5 náhodných vozidiel zo živých polôh (otvorené dáta mesta, geoportal.bratislava.sk).
Nič neposiela na Discord a nič neukladá."""
import asyncio
import random

import bot


def pick(vehicles, n=5):
    """Náhodných n rôznych vozidiel; prednosť majú údaje staré najviac 10 minút."""
    unique = {str(v.get("vehiclenumber") or "").strip(): v for v in vehicles}
    unique.pop("", None)
    fresh = [v for v in unique.values()
             if isinstance(v.get("updateage"), (int, float)) and v["updateage"] <= 600]
    pool = fresh or list(unique.values())
    return random.sample(pool, min(n, len(pool))), len(fresh)


async def main():
    session = bot.make_session()
    try:
        vehicles = await bot.fetch_live_vehicles(session)
    except bot.GeoEmpty as e:
        raise SystemExit(f"Zdroj je dostupný, ale neobsahuje žiadne vozidlo: {e.args[0]}")
    except RuntimeError as e:
        raise SystemExit(str(e))
    finally:
        await session.close()
    chosen, fresh = pick(vehicles)
    if not chosen:
        raise SystemExit("Zdroj nevrátil žiadne vozidlo s evidenčným číslom.")
    if not fresh:
        print("POZOR: žiadny údaj nie je mladší ako 10 minút, vozidlá nemusia byť živé.")
    for i, v in enumerate(chosen, 1):
        print(f"\n--- {i}. ---\n{bot.describe_vehicle(v)[3].replace('**', '')}")


if __name__ == "__main__":
    asyncio.run(main())
