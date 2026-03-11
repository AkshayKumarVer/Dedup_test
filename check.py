import pandas as pd
import numpy as np

df1 = pd.read_excel("input2.xlsx")
df2 = pd.read_excel("matched_output.xlsx")

df_merge = pd.merge(df1, df2, on=["Sr"], how="left")

df_merge["same_flag"] = (df_merge["Name"] == df_merge["match"]).astype(int)

df_merge.to_excel("matched_output_check.xlsx", index=False)