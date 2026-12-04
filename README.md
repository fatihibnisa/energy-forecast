# EnergoPrognoz — elektr iste'molini prognozlash

Ob-havo va kalendar omillari asosida soatlik va kunlik elektr iste'molini prognozlash hamda cho'qqi yuklamadan 24 soat oldin ogohlantirish. LightGBM, XGBoost, LSTM, GRU.

![Boshqaruv paneli](screenshots/01.png)

![Prognoz tarixi](screenshots/02.png)

![Cho'qqi monitoringi](screenshots/03.png)

## Natijalar
| Gorizont | Eng yaxshi model | MAE, kW | Bazaviy usuldan yaxshilanish |
|---|---|---|---|
| 1 soat | LightGBM | 0,343 | 15,9 % |
| 1 kun | LightGBM | 0,454 | 19,1 % |
| 1 hafta | LightGBM | 0,450 | 21,5 % |

## Ishga tushirish
Python 3.10+ kerak.

- Windows: `Visual/SAYTNI_OCHISH.bat` faylini ikki marta bosing (birinchi marta kutubxonalar o'rnatiladi).
- Yoki qo'lda:

```bash
pip install -r Kod/requirements.txt
cd Kod/4_interfeys
uvicorn app:app --port 8002
```

Brauzerda: http://127.0.0.1:8002

## Ma'lumotlar
UCI Individual Household Electric Power Consumption (daqiqalik o'lchovlar) va Open-Meteo ob-havo arxivi. Asl katta fayl repoga kiritilmagan, `Kod/1_dataset/dataset_tahlil.py` yuklab oladi.
