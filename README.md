# 💊 MEDBOX
### SMART MEDICATION ADHERENCE SYSTEM

<p align="center">
  <strong>Intelligent Medication Management Through Embedded Systems & Mobile Integration</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/PROJECT-Core%20Course%20Project--II-0D9488?style=for-the-badge" />
  <img src="https://img.shields.io/badge/PLATFORM-Embedded%20%2B%20Mobile-2563EB?style=for-the-badge" />
  <img src="https://img.shields.io/badge/STATUS-Academic%20Project-7C3AED?style=for-the-badge" />
</p>

<p align="center">
  <em>Helping elderly individuals manage medication schedules through intelligent reminders, connected hardware and digital monitoring.</em>
</p>

---

## ◈ PROJECT OVERVIEW

Medication adherence is a significant challenge, particularly for elderly individuals and patients managing multiple medications. Conventional reminders often depend entirely on the user's ability to notice and respond to mobile notifications.

**MedBox** aims to address this challenge through an intelligent medicine management system that combines embedded hardware with mobile application technology.

The system brings together scheduled medication reminders, physical compartment interaction, visual and audible indicators, and digital medication activity tracking.

The objective is to make medication management more accessible, organised and convenient for patients while supporting caregiver awareness.

## ◈ HARDWARE PROTOTYPE

<p align="center">
  <img src="images/MedBox_Hardware_Prototype.webp" width="85%" alt="MedBox physical hardware prototype" />
</p>

<p align="center">
  <em>MedBox – Physical Hardware Prototype</em>
</p>

The prototype integrates microcontroller development boards, electronic components, display modules, indicator LEDs and user interaction controls.

## ◈ KEY CAPABILITIES

<table>
<tr>
<td width="50%" valign="top">

### ⏰ Smart Reminders
Medication reminders based on configured schedules.

### 💡 Visual Indication
LED indicators provide visual guidance for medication compartments.

### 🔊 Audio Alerts
Audible alerts help users recognise scheduled medication events.

</td>
<td width="50%" valign="top">

### 📱 Mobile Integration
Bluetooth connectivity between the mobile application and hardware.

### 📊 Activity Tracking
Medication schedules, intake records and device status management.

### 📴 Offline-First Operation
Local storage supports access to application data without continuous internet connectivity.

</td>
</tr>
</table>

## ◈ SYSTEM ARCHITECTURE

The implementation architecture uses a mobile application and embedded controllers communicating through Bluetooth and UART.

```mermaid
flowchart TB
    A["Flutter Mobile Application"]
    B["BLoC State Management"]
    C["Hive Local Database"]
    D["Bluetooth Communication"]
    E["ESP32-S3 Master Controller"]
    F["ESP8266 Secondary Controller"]
    G["Medicine Compartments"]
    H["Buzzer and Indicators"]

    A <--> B
    B <--> C
    A <--> D
    D <--> E
    E <--> F
    E --> G
    F --> H
```

### Hardware Architecture

| Component | Function |
|---|---|
| ESP32-S3 | Primary controller |
| ESP8266 | Secondary controller |
| OLED Display | System and medication information |
| LEDs | Compartment indication |
| Push Buttons | User acknowledgement |
| Buzzer | Audible alerts |
| UART | Inter-controller communication |

### Mobile Application Architecture

| Technology | Purpose |
|---|---|
| Flutter | Cross-platform application |
| Dart | Application development |
| BLoC | State management |
| Hive | Local NoSQL storage |
| Bluetooth | Hardware communication |

## ◈ TECHNOLOGY STACK

<p align="center">
  <img src="https://img.shields.io/badge/Flutter-02569B?style=for-the-badge&logo=flutter&logoColor=white" />
  <img src="https://img.shields.io/badge/Dart-0175C2?style=for-the-badge&logo=dart&logoColor=white" />
  <img src="https://img.shields.io/badge/ESP32-E7352C?style=for-the-badge&logo=espressif&logoColor=white" />
  <img src="https://img.shields.io/badge/Arduino_IDE-00979D?style=for-the-badge&logo=arduino&logoColor=white" />
  <img src="https://img.shields.io/badge/Bluetooth-0082FC?style=for-the-badge&logo=bluetooth&logoColor=white" />
</p>

## ◈ WORKING METHODOLOGY

1. **Schedule Management** – Medication schedules are configured through the mobile application.
2. **Device Communication** – The application communicates with the embedded system through Bluetooth.
3. **Reminder Activation** – The controller manages the scheduled medication reminder.
4. **User Interaction** – Visual indicators and audible alerts guide the patient.
5. **Dose Acknowledgement** – User interaction is recorded by the system.
6. **Activity Storage** – Medication schedules and intake records are maintained locally.

## ◈ PROJECT DOCUMENTATION

Project presentations, detailed technical documentation, final academic reports and additional implementation materials will be organised in the repository.

| Resource | Description |
|---|---|
| Project Presentation | Concept and review presentation |
| Project Documentation | System description and design |
| Final Report | Complete academic project report |
| Hardware Gallery | Prototype and circuit photographs |

## ◈ FUTURE ENHANCEMENTS

- Secure electronic compartment locking.
- Improved medication verification mechanisms.
- Enhanced caregiver notification integration.
- Battery monitoring and power optimisation.
- Expanded cloud-based monitoring capabilities.

*These are proposed enhancement areas, not claims that all these features are already implemented.*

## ◈ PROJECT INFORMATION

| Detail | Information |
|---|---|
| Project | MedBox |
| Category | Embedded Systems & Mobile Application |
| Institution | Chennai Institute of Technology |
| Department | Electronics and Communication Engineering |
| Course | Core Course Project – II |
| Presented by | K. Ranesh Kadhir |
| Guided by | Mr. Anand |

---

<p align="center">
  <strong>MEDBOX</strong><br/>
  <em>Smarter Medication Management. Better Everyday Care.</em>
</p>

<p align="center">
  <sub>Developed as an academic engineering project.</sub>
</p>

> **Disclaimer:** MedBox is an academic engineering project, not a certified medical device. It is not intended to replace professional medical advice or clinical medication instructions.</p>
