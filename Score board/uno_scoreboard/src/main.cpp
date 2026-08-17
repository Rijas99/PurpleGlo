/*
  P10 DMD - score/time + brightness + TF Mini + Serial/UDP

  Libraries:
    - DMD2 (Freetronics)  -> dmd.setBrightness(0..255)
    - Ethernet (W5100 / W5500 shield)

  P10 wiring (Uno):
    OE->D9  A->D6  B->D7  CLK->D13  SCLK->D8  R->D11
    GND->GND  VCC->external 5V

  TF Mini Plus (unchanged - hardware Serial pins 0/1):
    TF Mini TX -> Arduino RX (D0)
    TF Mini RX -> Arduino TX (D1)
    TF Mini GND -> GND
    TF Mini +5V -> 5V
    Disconnect TX/RX when uploading.

  Serial Monitor 115200, line ending "Newline":
    S         = 3..2..1 countdown (centered), then start game
    R         = reset
    H         = show HELLO
    P         = blank screen
    B:value   = brightness 0..255 (saved in EEPROM)
    + / -     = brightness up / down (saved in EEPROM)

  Network:
    Arduino IP 192.168.4.3  listen UDP 8888
    PC      IP 192.168.4.10 send replies to UDP 8889

  UDP commands (to Arduino:8888): S, R, H, P, B:value, + / -
  UDP replies (to PC:8889):
    S:1 / S:2 / S:3 ...  = score after each point
    e                    = 60s timer finished

  No win/lose. Scoring continues until the 60s timer ends.
  After time is up, final score/time stay on the board until S.

  Hoop detection (TF Mini Plus looking up, 5 cm below rim):
    Rim diameter 44 cm. Score on ball entering the 8..48 cm zone.
    Re-arm only when the beam is empty (distance beyond 48 cm).
    Distances closer than 8 cm still mean the ball is over the sensor.

  Buttons (to GND): D2 score+  D3 score-  D4 reset
*/

#include <SPI.h>
#include <EEPROM.h>
#include <DMD2.h>
#include <Ethernet.h>
#include <EthernetUDP.h>
#include "fonts/SystemFont5x7.h"
#include "fonts/Arial_Black_16.h"

#define DISPLAYS_ACROSS 1
#define DISPLAYS_DOWN 1
#define PANEL_W 32
#define PANEL_H 16

SPIDMD dmd(DISPLAYS_ACROSS, DISPLAYS_DOWN);
EthernetUDP Udp;

// ---- Network config ----
byte mac[] = { 0xDE, 0xAD, 0xBE, 0xEF, 0xFE, 0xED };
IPAddress ip(192, 168, 4, 3);                 // Arduino
const unsigned int UDP_PORT = 8888;           // Arduino listen
IPAddress pcIp(192, 168, 4, 10);              // PC
const unsigned int PC_UDP_PORT = 8889;        // PC listen (replies)

const int PIN_ETH_CS = 10;

const int PIN_SCORE_UP = 2;
const int PIN_SCORE_DOWN = 3;
const int PIN_TIMER_BTN = 4;

const int TIMER_SECONDS = 60;
const int COUNTDOWN_START = 3;
const unsigned long COUNTDOWN_STEP_MS = 1000;

// Rim Ø44 cm, LiDAR 5 cm below looking up through center.
const int BALL_MIN_CM = 8;
const int BALL_MAX_CM = 48;
const int MIN_STRENGTH = 50;
const int HIT_CONFIRM_SAMPLES = 1;
const int CLEAR_CONFIRM_SAMPLES = 6;
const unsigned long DETECT_COOLDOWN_MS = 800;

const int DIGIT_W = 6;
const int DIGIT_GAP = 1;
const int DIGIT_STEP = DIGIT_W + DIGIT_GAP;
const int SPLIT_X = 15;
const int TIME_X = 1;
const int SCORE_X = 18;
const int DIGIT_Y = 1;
const int DIGIT_H = 14;

const int EE_MAGIC_ADDR = 0;
const int EE_BRIGHT_ADDR = 1;
const byte EE_MAGIC = 0xA5;

int score = 0;
int secondsLeft = TIMER_SECONDS;
bool timerRunning = false;
bool gameStarted = false;
bool gameEnded = false;
bool countdownActive = false;
bool showingHello = false;
bool blankScreen = false;
int countdownValue = 0;

unsigned long lastSecondMs = 0;
unsigned long lastBtnMs = 0;
unsigned long lastDetectMs = 0;
unsigned long lastUdpPollMs = 0;
unsigned long lastCountdownMs = 0;
const unsigned long DEBOUNCE_MS = 200;
const unsigned long UDP_POLL_MS = 20;

bool beamBlocked = false;
byte hitCount = 0;
byte clearCount = 0;

byte brightnessPwm = 255;

const byte SEG_A = 0x01;
const byte SEG_B = 0x02;
const byte SEG_C = 0x04;
const byte SEG_D = 0x08;
const byte SEG_E = 0x10;
const byte SEG_F = 0x20;
const byte SEG_G = 0x40;

const byte SEGMENTS[10] = {
  SEG_A | SEG_B | SEG_C | SEG_D | SEG_E | SEG_F,
  SEG_B | SEG_C,
  SEG_A | SEG_B | SEG_D | SEG_E | SEG_G,
  SEG_A | SEG_B | SEG_C | SEG_D | SEG_G,
  SEG_B | SEG_C | SEG_F | SEG_G,
  SEG_A | SEG_C | SEG_D | SEG_F | SEG_G,
  SEG_A | SEG_C | SEG_D | SEG_E | SEG_F | SEG_G,
  SEG_A | SEG_B | SEG_C,
  SEG_A | SEG_B | SEG_C | SEG_D | SEG_E | SEG_F | SEG_G,
  SEG_A | SEG_B | SEG_C | SEG_D | SEG_F | SEG_G
};

void udpSend(const char* msg) {
  Udp.beginPacket(pcIp, PC_UDP_PORT);
  Udp.write(msg);
  Udp.endPacket();
}

void replyScore() {
  char buf[16];
  snprintf(buf, sizeof(buf), "S:%d", score);
  udpSend(buf);
}

void fillBox(int x, int y, int w, int h) {
  dmd.drawFilledBox(x, y, x + w - 1, y + h - 1, GRAPHICS_ON);
}

void clearRegion(int x1, int y1, int x2, int y2) {
  for (int y = y1; y <= y2; y++) {
    for (int x = x1; x <= x2; x++) {
      dmd.setPixel(x, y, GRAPHICS_OFF);
    }
  }
}

void drawSplitLine() {
  dmd.drawLine(SPLIT_X, 0, SPLIT_X, 15, GRAPHICS_ON);
  dmd.drawLine(SPLIT_X + 1, 0, SPLIT_X + 1, 15, GRAPHICS_ON);
}

void drawBigDigit(int x, int y, byte digit) {
  if (digit > 9) return;
  byte seg = SEGMENTS[digit];
  if (seg & SEG_A) fillBox(x + 0, y + 0, 6, 2);
  if (seg & SEG_F) fillBox(x + 0, y + 0, 2, 7);
  if (seg & SEG_B) fillBox(x + 4, y + 0, 2, 7);
  if (seg & SEG_G) fillBox(x + 0, y + 6, 6, 2);
  if (seg & SEG_E) fillBox(x + 0, y + 7, 2, 7);
  if (seg & SEG_C) fillBox(x + 4, y + 7, 2, 7);
  if (seg & SEG_D) fillBox(x + 0, y + 12, 6, 2);
}

void drawTwoDigits(int x, int value) {
  if (value < 0) value = 0;
  if (value > 99) value = 99;
  drawBigDigit(x, DIGIT_Y, value / 10);
  drawBigDigit(x + DIGIT_STEP, DIGIT_Y, value % 10);
}

void updateTimeDisplay() {
  int x2 = TIME_X + DIGIT_STEP + DIGIT_W - 1;
  clearRegion(TIME_X, DIGIT_Y, x2, DIGIT_Y + DIGIT_H - 1);
  drawTwoDigits(TIME_X, secondsLeft);
}

void updateScoreDisplay() {
  int x2 = SCORE_X + DIGIT_STEP + DIGIT_W - 1;
  clearRegion(SCORE_X, DIGIT_Y, x2, DIGIT_Y + DIGIT_H - 1);
  drawTwoDigits(SCORE_X, score);
}

void drawScreen() {
  dmd.clearScreen();
  drawTwoDigits(TIME_X, secondsLeft);
  drawTwoDigits(SCORE_X, score);
  drawSplitLine();
}

// Full-panel bold digit, centered horizontally and vertically
void drawCountdownDigit(int value) {
  char buf[2];
  buf[0] = (char)('0' + value);
  buf[1] = '\0';

  dmd.clearScreen();
  dmd.selectFont(Arial_Black_16);
  int w = (int)dmd.stringWidth(buf);
  int x = (PANEL_W - w) / 2;
  if (x < 0) x = 0;
  dmd.drawString(x, 0, buf);
}

void drawHello() {
  dmd.clearScreen();
  dmd.selectFont(SystemFont5x7);
  dmd.drawString(1, 4, "HELLO");
}

void loadBrightness() {
  if (EEPROM.read(EE_MAGIC_ADDR) == EE_MAGIC) {
    brightnessPwm = EEPROM.read(EE_BRIGHT_ADDR);
  } else {
    brightnessPwm = 255;
    EEPROM.update(EE_MAGIC_ADDR, EE_MAGIC);
    EEPROM.update(EE_BRIGHT_ADDR, brightnessPwm);
  }
}

void setBrightnessPwm(int value) {
  if (value < 0) value = 0;
  if (value > 255) value = 255;
  brightnessPwm = (byte)value;
  dmd.setBrightness(brightnessPwm);
  EEPROM.update(EE_MAGIC_ADDR, EE_MAGIC);
  EEPROM.update(EE_BRIGHT_ADDR, brightnessPwm);
}

void resetLidarDetect() {
  beamBlocked = false;
  hitCount = 0;
  clearCount = 0;
}

void stopAnimations() {
  countdownActive = false;
  showingHello = false;
  blankScreen = false;
}

void resetGame() {
  if (gameEnded) return;

  stopAnimations();
  timerRunning = false;
  gameStarted = false;
  gameEnded = false;
  score = 0;
  secondsLeft = TIMER_SECONDS;
  resetLidarDetect();
  drawScreen();
}

// Timer finished — hold final score/time until S, notify PC with "e"
void endGame() {
  if (gameEnded) return;
  stopAnimations();
  timerRunning = false;
  gameStarted = false;
  gameEnded = true;
  drawScreen();
  udpSend("e");
}

void beginPlay() {
  stopAnimations();
  gameStarted = true;
  gameEnded = false;
  score = 0;
  secondsLeft = TIMER_SECONDS;
  timerRunning = true;
  lastSecondMs = millis();
  resetLidarDetect();
  drawScreen();
}

void beginCountdown() {
  stopAnimations();
  gameEnded = false;
  gameStarted = false;
  timerRunning = false;
  score = 0;
  secondsLeft = TIMER_SECONDS;
  countdownActive = true;
  countdownValue = COUNTDOWN_START;
  lastCountdownMs = millis();
  resetLidarDetect();
  drawCountdownDigit(countdownValue);
}

void showHello() {
  stopAnimations();
  timerRunning = false;
  gameStarted = false;
  gameEnded = false;
  showingHello = true;
  resetLidarDetect();
  drawHello();
}

void showBlank() {
  stopAnimations();
  timerRunning = false;
  gameStarted = false;
  gameEnded = false;
  blankScreen = true;
  resetLidarDetect();
  dmd.clearScreen();
}

void increaseScore() {
  if (countdownActive || showingHello || blankScreen) return;
  if (!gameStarted || !timerRunning || gameEnded) return;
  if (score >= 99) return;

  score++;
  updateScoreDisplay();
  replyScore();
}

void onLidarSample(int16_t tfDist, int16_t tfFlux) {
  if (countdownActive || showingHello || blankScreen) return;
  if (!gameStarted || !timerRunning || gameEnded) return;
  if (tfDist <= 0) return;

  bool inBall = (tfFlux >= MIN_STRENGTH) &&
                (tfDist >= BALL_MIN_CM) &&
                (tfDist <= BALL_MAX_CM);
  // Empty hoop looks at the ceiling (far). A close reading is the ball
  // passing over the sensor — that must not re-arm, or one shot scores twice.
  bool beamClear = (tfDist > BALL_MAX_CM);

  if (!beamBlocked) {
    if (inBall) {
      hitCount++;
      clearCount = 0;
      if (hitCount >= HIT_CONFIRM_SAMPLES) {
        unsigned long t = millis();
        if (t - lastDetectMs >= DETECT_COOLDOWN_MS) {
          lastDetectMs = t;
          increaseScore();
        }
        beamBlocked = true;
        hitCount = 0;
      }
    } else {
      hitCount = 0;
    }
  } else {
    if (beamClear) {
      clearCount++;
      if (clearCount >= CLEAR_CONFIRM_SAMPLES) {
        beamBlocked = false;
        clearCount = 0;
      }
    } else {
      clearCount = 0;
    }
  }
}

void handleCommandLine(char* buf) {
  char* p = buf;
  while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++;
  if (p != buf) memmove(buf, p, strlen(p) + 1);
  int n = strlen(buf);
  while (n > 0 && (buf[n - 1] == ' ' || buf[n - 1] == '\t' ||
                   buf[n - 1] == '\r' || buf[n - 1] == '\n')) {
    buf[--n] = '\0';
  }
  if (n == 0) return;

  if ((buf[0] == 'B' || buf[0] == 'b') && buf[1] == ':') {
    setBrightnessPwm(atoi(buf + 2));
    return;
  }

  if (n == 1) {
    char c = buf[0];
    if (c == 'S' || c == 's') beginCountdown();
    else if (c == 'R' || c == 'r') resetGame();
    else if (c == 'H' || c == 'h') showHello();
    else if (c == 'P' || c == 'p') showBlank();
    else if (c == '+') {
      int v = (int)brightnessPwm + 25;
      if (v > 255) v = 255;
      setBrightnessPwm(v);
    } else if (c == '-') {
      int v = (int)brightnessPwm - 25;
      if (v < 0) v = 0;
      setBrightnessPwm(v);
    }
  }
}

void pollUdpCommands() {
  int packetSize = Udp.parsePacket();
  if (packetSize <= 0) return;

  char buf[32];
  int n = Udp.read(buf, sizeof(buf) - 1);
  if (n <= 0) return;
  buf[n] = '\0';
  handleCommandLine(buf);
}

void serviceSerial() {
  static uint8_t frame[9];
  static byte frameLen = 0;
  static char cmd[20];
  static byte cmdLen = 0;

  while (Serial.available() > 0) {
    uint8_t b = (uint8_t)Serial.read();

    if (frameLen == 0) {
      if (b == 0x59) {
        frame[0] = 0x59;
        frameLen = 1;
        continue;
      }
    } else if (frameLen == 1) {
      if (b == 0x59) {
        frame[1] = 0x59;
        frameLen = 2;
        continue;
      }
      frameLen = 0;
    } else {
      frame[frameLen++] = b;
      if (frameLen >= 9) {
        uint16_t sum = 0;
        for (byte i = 0; i < 8; i++) sum += frame[i];
        if ((uint8_t)(sum & 0xFF) == frame[8]) {
          int16_t dist = (int16_t)(frame[2] | ((uint16_t)frame[3] << 8));
          int16_t flux = (int16_t)(frame[4] | ((uint16_t)frame[5] << 8));
          onLidarSample(dist, flux);
        }
        frameLen = 0;
      }
      continue;
    }

    if (b == '\r' || b == '\n') {
      if (cmdLen > 0) {
        cmd[cmdLen] = '\0';
        handleCommandLine(cmd);
        cmdLen = 0;
      }
      continue;
    }

    if (b >= 32 && b <= 126) {
      if (cmdLen < sizeof(cmd) - 1) cmd[cmdLen++] = (char)b;
      else cmdLen = 0;
    }
  }
}

void setup() {
  pinMode(10, OUTPUT);
  digitalWrite(10, HIGH);

  Serial.begin(115200);

  pinMode(PIN_SCORE_UP, INPUT_PULLUP);
  pinMode(PIN_SCORE_DOWN, INPUT_PULLUP);
  pinMode(PIN_TIMER_BTN, INPUT_PULLUP);

  loadBrightness();

  Ethernet.begin(mac, ip);
  Udp.begin(UDP_PORT);
  dmd.setOtherCS(PIN_ETH_CS);

  dmd.setBrightness(brightnessPwm);
  dmd.begin();

  drawScreen();
}

void loop() {
  unsigned long now = millis();

  serviceSerial();

  if (now - lastUdpPollMs >= UDP_POLL_MS) {
    lastUdpPollMs = now;
    pollUdpCommands();
  }

  if (countdownActive && (now - lastCountdownMs >= COUNTDOWN_STEP_MS)) {
    lastCountdownMs = now;
    countdownValue--;
    if (countdownValue >= 1) {
      drawCountdownDigit(countdownValue);
    } else {
      beginPlay();
    }
  }

  if (timerRunning && !gameEnded && !countdownActive && !blankScreen &&
      (now - lastSecondMs >= 1000)) {
    lastSecondMs = now;
    if (secondsLeft > 0) {
      secondsLeft--;
      updateTimeDisplay();
    }
    if (secondsLeft == 0) {
      endGame();
    }
  }

  if (now - lastBtnMs < DEBOUNCE_MS) return;

  if (digitalRead(PIN_SCORE_UP) == LOW) {
    lastBtnMs = now;
    if (!gameEnded && !countdownActive && !showingHello && !blankScreen) {
      increaseScore();
    }
  } else if (digitalRead(PIN_SCORE_DOWN) == LOW) {
    lastBtnMs = now;
    if (gameStarted && timerRunning && !gameEnded &&
        !countdownActive && !showingHello && !blankScreen && score > 0) {
      score--;
      updateScoreDisplay();
      replyScore();
    }
  } else if (digitalRead(PIN_TIMER_BTN) == LOW) {
    lastBtnMs = now;
    resetGame();
  }
}