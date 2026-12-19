# MediQueue UML Models

These are editable Mermaid model definitions. Paste each fenced diagram into a Mermaid-compatible
Markdown viewer or Mermaid Live Editor to render it.

## 1. Use Case Diagram
```mermaid
flowchart LR
  Patient([Patient / Caregiver])
  Reception([Receptionist])
  Doctor([Doctor])
  Admin([Hospital Administrator])
  SMS([SMS Gateway])
  HIS([Hospital System])
  subgraph MediQueue
    UC1((Register / Find Patient))
    UC2((Search Available Slots))
    UC3((Book Appointment))
    UC4((Cancel / Reschedule))
    UC5((Check In Patient))
    UC6((View Queue))
    UC7((Manage Doctors & Schedules))
    UC8((Manage Users & Roles))
    UC9((Send SMS Notification))
    UC10((Synchronise Hospital Data))
    UC11((View Daily Appointments))
  end
  Patient --> UC1
  Patient --> UC2
  Patient --> UC3
  Patient --> UC4
  Patient --> UC6
  Reception --> UC1
  Reception --> UC3
  Reception --> UC4
  Reception --> UC5
  Reception --> UC6
  Doctor --> UC11
  Doctor --> UC6
  Admin --> UC7
  Admin --> UC8
  SMS --> UC9
  HIS <--> UC10
  UC3 --> UC9
  UC4 --> UC9
```

## 2. Class Diagram
```mermaid
classDiagram
  class Patient {
    +int patientId
    +string name
    +string phone
    +updateProfile()
  }
  class Hospital {
    +int hospitalId
    +string name
  }
  class Department {
    +int departmentId
    +string name
  }
  class Doctor {
    +int doctorId
    +string name
    +string specialty
  }
  class AvailabilitySlot {
    +int slotId
    +datetime startTime
    +datetime endTime
    +string status
    +reserve()
    +release()
  }
  class Appointment {
    +int appointmentId
    +string status
    +datetime createdAt
    +confirm()
    +cancel()
    +reschedule()
  }
  class QueueToken {
    +int tokenId
    +int sequenceNo
    +string status
    +activate()
    +complete()
  }
  class User {
    +int userId
    +string username
    +string status
  }
  class Role {
    +int roleId
    +string roleName
    +string permissions
  }
  class Notification {
    +int notificationId
    +string channel
    +string status
    +send()
    +retry()
  }
  class AuditEvent {
    +int eventId
    +string action
    +datetime timestamp
  }
  Hospital "1" --> "1..*" Department
  Department "1" --> "1..*" Doctor
  Doctor "1" --> "0..*" AvailabilitySlot
  Patient "1" --> "0..*" Appointment
  AvailabilitySlot "1" --> "0..1" Appointment
  Appointment "1" --> "0..1" QueueToken
  Appointment "1" --> "0..*" Notification
  User "*" --> "1" Role
  User "1" --> "0..*" AuditEvent
```

## 3. Sequence Diagram – Booking
```mermaid
sequenceDiagram
  actor Patient
  participant UI as MediQueue UI
  participant BS as Booking Service
  participant PS as Patient Service
  participant SS as Schedule Service
  participant DB as Database
  participant NS as Notification Service
  participant SMS as SMS Gateway
  Patient->>UI: Choose doctor, date and slot
  UI->>BS: Request available slots
  BS->>SS: getAvailableSlots(criteria)
  SS->>DB: Query unreserved slots
  DB-->>SS: Available slots
  SS-->>UI: Display slots
  Patient->>UI: Confirm booking
  UI->>BS: createBooking(patient, slot)
  BS->>PS: validatePatient(patient)
  PS-->>BS: Patient valid
  BS->>DB: Begin transaction and reserve slot
  alt Slot available
    BS->>DB: Insert appointment and commit
    BS->>NS: Enqueue confirmation
    BS-->>UI: Booking reference
    NS->>SMS: Send confirmation SMS
    SMS-->>NS: Delivery result
  else Slot already taken
    BS->>DB: Roll back transaction
    BS-->>UI: Slot conflict; choose another
  end
```

## 4. Activity Diagram – Booking
```mermaid
flowchart TD
  A([Start]) --> B[Enter or find patient]
  B --> C{Patient valid?}
  C -- No --> D[Show validation error]
  D --> B
  C -- Yes --> E[Search doctor and date]
  E --> F[Display available slots]
  F --> G[Select a slot]
  G --> H{Slot still available?}
  H -- No --> I[Show conflict and refresh slots]
  I --> F
  H -- Yes --> J[Reserve slot atomically]
  J --> K[Create appointment]
  K --> L[Write audit event]
  L --> M[Queue SMS notification]
  M --> N[Show booking reference]
  N --> O([End])
```
