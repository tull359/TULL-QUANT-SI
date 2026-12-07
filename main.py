# NostalgiaForInfinityX - Clean Version for Tull
# Trend H4 + H1 - Copy Piece 1

from freqtrade.strategy import IStrategy, IntParameter
from pandas import DataFrame
import talib.abstract as ta

class NostalgiaForInfinityX(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = '5m'
    startup_candle_count = 400
    can_short = True
    stoploss = -0.10
    trailing_stop = True
    trailing_stop_positive = 0.01
    trailing_stop_positive_offset = 0.03
    minimal_roi = {"0": 0.10, "30": 0.05, "60": 0.02, "120": 0.0}
      def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # H4 Trend
        dataframe['ema50_h4'] = ta.EMA(dataframe, timeperiod=50)
        dataframe['ema200_h4'] = ta.EMA(dataframe, timeperiod=200)
        dataframe['trend_up'] = dataframe['ema50_h4'] > dataframe['ema200_h4']
        dataframe['trend_down'] = dataframe['ema50_h4'] < dataframe['ema200_h4']

        # H1 Pullback
        dataframe['ema20'] = ta.EMA(dataframe, timeperiod=20)
        dataframe['ema50'] = ta.EMA(dataframe, timeperiod=50)
        dataframe['rsi'] = ta.RSI(dataframe, timeperiod=14)

        # Fresh Zone - price near EMA, not too far
        dataframe['near_ema'] = (dataframe['close'] - dataframe['ema20']).abs() / dataframe['close'] < 0.005

        return dataframe
            def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # LONG - Trend UP + Pullback to EMA + RSI not overbought
        dataframe.loc[
            (
                (dataframe['trend_up'] == True) &
                (dataframe['close'] > dataframe['ema20']) &
                (dataframe['close'] > dataframe['ema50']) &
                (dataframe['near_ema'] == True) &
                (dataframe['rsi'] > 45) &
                (dataframe['rsi'] < 70) &
                (dataframe['volume'] > 0)
            ),
            'enter_long'] = 1

        # SHORT - Trend DOWN + Pullback to EMA
        dataframe.loc[
            (
                (dataframe['trend_down'] == True) &
                (dataframe['close'] < dataframe['ema20']) &
                (dataframe['close'] < dataframe['ema50']) &
                (dataframe['near_ema'] == True) &
                (dataframe['rsi'] < 55) &
                (dataframe['rsi'] > 30) &
                (dataframe['volume'] > 0)
            ),
            'enter_short'] = 1

        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # Exit LONG when trend flips
        dataframe.loc[
            (
                (dataframe['trend_up'] == False) &
                (dataframe['close'] < dataframe['ema50'])
            ),
            'exit_long'] = 1

        # Exit SHORT when trend flips
        dataframe.loc[
            (
                (dataframe['trend_down'] == False) &
                (dataframe['close'] > dataframe['ema50'])
            ),
            'exit_short'] = 1

        return dataframe
