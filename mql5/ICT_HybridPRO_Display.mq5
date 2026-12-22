//+------------------------------------------------------------------+
//| ICT Hybrid PRO v3 — Chart Display                                |
//| Reads signals from Python bot and draws on chart                 |
//+------------------------------------------------------------------+
#property indicator_chart_window
#property indicator_plots 0
#property strict

input int    UpdateIntervalMs = 1000;  // Update interval (ms)
input color  BuyColor         = clrLime;
input color  SellColor        = clrRed;
input color  LevelColor       = clrGold;
input color  FractalHighColor = clrOrangeRed;
input color  FractalLowColor  = clrSpringGreen;

string gPrefix = "ICT_";
int    gTimer  = 0;

//+------------------------------------------------------------------+
int OnInit()
{
   EventSetMillisecondTimer(UpdateIntervalMs);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
   ObjectsDeleteAll(0, gPrefix);
}

//+------------------------------------------------------------------+
int OnCalculate(const int rates_total, const int prev_calculated,
                const datetime &time[], const double &open[],
                const double &high[], const double &low[],
                const double &close[], const long &tick_volume[],
                const long &volume[], const int &spread[])
{
   return rates_total;
}

//+------------------------------------------------------------------+
void OnTimer()
{
   ReadAndDraw();
}

//+------------------------------------------------------------------+
void ReadAndDraw()
{
   string filename = "ICT_" + Symbol() + ".json";
   int handle = FileOpen(filename, FILE_READ | FILE_TXT | FILE_COMMON);

   if(handle == INVALID_HANDLE)
      return;

   string content = "";
   while(!FileIsEnding(handle))
      content += FileReadString(handle);
   FileClose(handle);

   if(StringLen(content) < 10)
      return;

   // Parse JSON manually (MQL5 has no JSON lib)
   string htfDir      = ExtractString(content, "htf_direction");
   int    bullScore    = (int)ExtractNumber(content, "bull_score");
   int    bearScore    = (int)ExtractNumber(content, "bear_score");
   string session      = ExtractString(content, "session");
   bool   forecastOn   = ExtractBool(content, "active");
   string fcDir        = ExtractString(content, "direction");
   double fcEntry      = ExtractNumber(content, "entry");
   double fcTarget     = ExtractNumber(content, "target");
   double fcSL         = ExtractNumber(content, "\"sl\"");
   int    fcScore      = (int)ExtractNumber(content, "score");
   bool   targetHit    = ExtractBool(content, "target_reached");
   double fracHigh     = ExtractNumber(content, "fractal_high");
   double fracLow      = ExtractNumber(content, "fractal_low");
   double pdh          = ExtractNumber(content, "\"pdh\"");
   double pdl          = ExtractNumber(content, "\"pdl\"");
   double pwh          = ExtractNumber(content, "\"pwh\"");
   double pwl          = ExtractNumber(content, "\"pwl\"");

   ObjectsDeleteAll(0, gPrefix);

   // --- Dashboard ---
   int y = 30;
   DrawLabel("dash_title", "ICT HYBRID PRO v3", 10, y, clrWhite, 10);  y += 20;
   DrawLabel("dash_htf", "HTF: " + htfDir, 10, y, htfDir == "BULL" ? BuyColor : htfDir == "BEAR" ? SellColor : clrGray, 9);  y += 18;
   DrawLabel("dash_score", "Score: " + IntegerToString(bullScore) + " / " + IntegerToString(bearScore), 10, y, clrWhite, 9);  y += 18;
   DrawLabel("dash_session", "Session: " + session, 10, y, clrYellow, 9);  y += 18;

   if(forecastOn)
   {
      color fcColor = fcDir == "BUY" ? BuyColor : SellColor;
      DrawLabel("dash_fc", "Forecast: " + fcDir + " (" + IntegerToString(fcScore) + "/10)", 10, y, fcColor, 9);  y += 18;
      DrawLabel("dash_entry", "Entry: " + DoubleToString(fcEntry, _Digits), 10, y, clrWhite, 9);  y += 18;
      DrawLabel("dash_tp", "TP: " + DoubleToString(fcTarget, _Digits), 10, y, BuyColor, 9);  y += 18;
      DrawLabel("dash_sl", "SL: " + DoubleToString(fcSL, _Digits), 10, y, SellColor, 9);  y += 18;
      DrawLabel("dash_status", "Status: " + (targetHit ? "TARGET HIT" : "WAITING"), 10, y, targetHit ? BuyColor : clrOrange, 9);  y += 18;

      // --- Entry/TP/SL lines ---
      DrawHLine("line_entry", fcEntry, clrWhite, STYLE_DOT, "Entry " + DoubleToString(fcEntry, _Digits));
      DrawHLine("line_tp", fcTarget, BuyColor, STYLE_DASH, "TP " + DoubleToString(fcTarget, _Digits));
      DrawHLine("line_sl", fcSL, SellColor, STYLE_DASH, "SL " + DoubleToString(fcSL, _Digits));
   }
   else
   {
      DrawLabel("dash_fc", "Forecast: NONE", 10, y, clrGray, 9);  y += 18;
   }

   // --- Liquidity levels ---
   if(pdh > 0)  DrawHLine("lvl_pdh", pdh, LevelColor, STYLE_DOT, "PDH");
   if(pdl > 0)  DrawHLine("lvl_pdl", pdl, LevelColor, STYLE_DOT, "PDL");
   if(pwh > 0)  DrawHLine("lvl_pwh", pwh, clrDodgerBlue, STYLE_DOT, "PWH");
   if(pwl > 0)  DrawHLine("lvl_pwl", pwl, clrDodgerBlue, STYLE_DOT, "PWL");

   // --- Fractal levels ---
   if(fracHigh > 0) DrawHLine("frac_high", fracHigh, FractalHighColor, STYLE_DASHDOT, "FH " + DoubleToString(fracHigh, _Digits));
   if(fracLow > 0)  DrawHLine("frac_low", fracLow, FractalLowColor, STYLE_DASHDOT, "FL " + DoubleToString(fracLow, _Digits));

   // --- Trade History (last 10) ---
   y += 10;
   DrawLabel("hist_title", "LAST TRADES", 10, y, clrWhite, 9);  y += 18;

   // Parse history array from JSON
   int histStart = StringFind(content, "\"history\"");
   if(histStart >= 0)
   {
      int arrStart = StringFind(content, "[", histStart);
      int arrEnd = StringFind(content, "]", arrStart);
      if(arrStart >= 0 && arrEnd > arrStart)
      {
         string histBlock = StringSubstr(content, arrStart, arrEnd - arrStart + 1);
         int idx = 0;
         int searchFrom = 0;

         while(idx < 10)
         {
            int objStart = StringFind(histBlock, "{", searchFrom);
            if(objStart < 0) break;
            int objEnd = StringFind(histBlock, "}", objStart);
            if(objEnd < 0) break;

            string obj = StringSubstr(histBlock, objStart, objEnd - objStart + 1);
            searchFrom = objEnd + 1;

            string dir    = ExtractString(obj, "direction");
            double entry  = ExtractNumber(obj, "entry");
            double slH    = ExtractNumber(obj, "\"sl\"");
            double tpH    = ExtractNumber(obj, "\"tp\"");
            string res    = ExtractString(obj, "result");
            int    sc     = (int)ExtractNumber(obj, "score");

            color resClr = res == "WIN" ? BuyColor : res == "LOSS" ? SellColor : clrOrange;
            string line = dir + " @ " + DoubleToString(entry, _Digits)
                        + " | SL:" + DoubleToString(slH, _Digits)
                        + " | TP:" + DoubleToString(tpH, _Digits)
                        + " [" + res + "]";

            DrawLabel("hist_" + IntegerToString(idx), line, 10, y, resClr, 8);
            y += 15;
            idx++;
         }
      }
   }

   ChartRedraw(0);
}

//+------------------------------------------------------------------+
void DrawLabel(string id, string text, int x, int y, color clr, int fontSize)
{
   string name = gPrefix + id;
   if(ObjectFind(0, name) < 0)
      ObjectCreate(0, name, OBJ_LABEL, 0, 0, 0);

   ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   ObjectSetString(0, name, OBJPROP_TEXT, text);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
   ObjectSetInteger(0, name, OBJPROP_FONTSIZE, fontSize);
   ObjectSetString(0, name, OBJPROP_FONT, "Consolas");
   ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
}

//+------------------------------------------------------------------+
void DrawHLine(string id, double price, color clr, ENUM_LINE_STYLE style, string tooltip)
{
   string name = gPrefix + id;
   if(ObjectFind(0, name) < 0)
      ObjectCreate(0, name, OBJ_HLINE, 0, 0, price);

   ObjectSetDouble(0, name, OBJPROP_PRICE, price);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
   ObjectSetInteger(0, name, OBJPROP_STYLE, style);
   ObjectSetInteger(0, name, OBJPROP_WIDTH, 1);
   ObjectSetString(0, name, OBJPROP_TOOLTIP, tooltip);
   ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, name, OBJPROP_BACK, true);
}

//+------------------------------------------------------------------+
// Simple JSON parsing helpers
//+------------------------------------------------------------------+
string ExtractString(string &json, string key)
{
   int pos = StringFind(json, "\"" + key + "\"");
   if(pos < 0) return "";

   int start = StringFind(json, "\"", pos + StringLen(key) + 3);
   if(start < 0) return "";
   start++;

   int end = StringFind(json, "\"", start);
   if(end < 0) return "";

   return StringSubstr(json, start, end - start);
}

//+------------------------------------------------------------------+
double ExtractNumber(string &json, string key)
{
   int pos = StringFind(json, key + "\"");
   if(pos < 0) pos = StringFind(json, key);
   if(pos < 0) return 0;

   int colon = StringFind(json, ":", pos);
   if(colon < 0) return 0;

   string sub = StringSubstr(json, colon + 1, 30);
   StringTrimLeft(sub);
   StringTrimRight(sub);

   // Handle null
   if(StringFind(sub, "null") == 0) return 0;

   double val = StringToDouble(sub);
   return val;
}

//+------------------------------------------------------------------+
bool ExtractBool(string &json, string key)
{
   int pos = StringFind(json, "\"" + key + "\"");
   if(pos < 0) return false;

   int colon = StringFind(json, ":", pos);
   if(colon < 0) return false;

   string sub = StringSubstr(json, colon + 1, 10);
   StringTrimLeft(sub);

   return (StringFind(sub, "true") == 0);
}
//+------------------------------------------------------------------+
