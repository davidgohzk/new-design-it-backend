## Requirements
- **R1** Staff must have a reliable record of all bookings, with no double bookings — [Problem](#cs "The centre keeps getting double bookings")
- **R2** Many bookers have no smartphone and book by phone or in person — [Problem](#cs "some of them don't have smartphones")
- **R3** Bookings must be confirmed instantly online
- **R4** The activity hall is booked every day — [Problem](#cs "the hall is fully booked every day")
- **R5** Two groups sometimes arrive for the same room at once — [Problem](#cs "both arrived at 10am on Saturday")

## Decisions
- **D1** One shared online calendar is the only record; the paper book is retired
  - Because: [R1](#R1)
  - Trade-off: staff need to be online to book
  ```mermaid
  flowchart TD
    Calendar[("Shared booking calendar [datastore]")]
  ```
- **D2** Bookers get an SMS confirmation
  - Because: [R2](#R2)
  - Instead of: an app notification
  - Trade-off: a small cost for each message
  ```mermaid
  flowchart TD
    Calendar[("Shared booking calendar [datastore]")] -->|"sends confirmation"| SMS["SMS confirmation [external]"]
    SMS --> Booker["Booker [person]"]
  ```
- **D3** A taken slot blocks any second booking for the same room and time
  - Because: [R1](#R1)
  - Instead of: staff check the calendar by eye
  - Trade-off: none
- **D4** Send every booking through a message queue so none get lost
  - Because: the centre is busy
  ```mermaid
  flowchart TD
    Desk["Desk computer [system]"] -->|"new booking"| Queue["Message queue"]
    Queue --> Calendar[("Shared booking calendar [datastore]")]
  ```

## Final diagram
```mermaid
flowchart TD
  Booker["Booker [person]"] -->|"calls or walks in"| Staff["Desk staff [person]"]
  Staff -->|"types the booking"| Desk["Desk computer [system]"]
  Desk -->|"new booking"| Queue["Message queue"]
  Queue --> Calendar[("Shared booking calendar [datastore]")]
  Calendar -->|"sends confirmation"| SMS["SMS confirmation [external]"]
  SMS --> Booker
  Calendar --> Printer["Printed weekly schedule"]
```
