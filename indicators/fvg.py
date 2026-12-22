import pandas as pd


class FairValueGap:

    def __init__(self):
        self.bull = False
        self.bear = False

    def calculate(self, df_m5: pd.DataFrame):
        self.bull = False
        self.bear = False

        if df_m5.empty or len(df_m5) < 5:
            return

        highs = df_m5["high"].values
        lows = df_m5["low"].values

        if lows[-2] > highs[-4]:
            self.bull = True

        if highs[-2] < lows[-4]:
            self.bear = True
