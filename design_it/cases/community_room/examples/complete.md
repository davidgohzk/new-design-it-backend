## Requirements
- **R1** Two groups must never hold the same room at the same time — [Problem](#cs "The centre keeps getting double bookings")
- **R2** There must be one record of bookings that staff can rely on — [Problem](#cs "every booking is written in one paper book") [Problem](#cs "The book isn't always within reach when the phone rings")
- **R3** It must handle about 30 bookings a week, and more in the school holidays — [Problem](#cs "about 30 bookings a week, and more during the school holidays")
- **R4** Bookers without a smartphone must be able to book by phone or in person — [Problem](#cs "some of them don't have smartphones")
- **R5** Every booker must get a confirmation they can receive — [Problem](#cs "asks how she will know the booking is confirmed")
- **R6** Every phone booking must reach the record — [Problem](#cs "Some notes never make it into the book.")
- **R7** Staff and weekend volunteers must be able to use it from one shared computer — [Problem](#cs "Two staff members work alternating shifts, and volunteers cover weekends.") [Problem](#cs "The front desk has one shared computer.")

## Decisions
- **D1** One shared online calendar is the only record of bookings
  - Because: [R2](#R2), [R6](#R6)
  - Instead of: keep the paper book and add a phone log
  - Trade-off: staff need to be online to book
  ```mermaid
  flowchart TD
    Desk["Desk computer [system]"] -->|"reads and writes bookings"| Calendar[("Hosted booking calendar [datastore]")]
  ```
- **D2** Desk staff enter phone and walk-in bookings at the desk computer while the booker waits
  - Because: [R4](#R4), [R6](#R6), [R7](#R7)
  - Instead of: write a note now and copy it in later
  - Trade-off: calls take a little longer
  ```mermaid
  flowchart TD
    Booker["Booker [person]"] -->|"calls or walks in"| Staff["Desk staff [person]"]
    Staff -->|"enters the booking"| Desk["Desk computer [system]"]
  ```
- **D3** The calendar refuses a booking when the room is already taken at that time
  - Because: [R1](#R1)
  - Instead of: staff check the calendar by eye before saving
  - Trade-off: staff must offer the caller another slot
  ```mermaid
  flowchart TD
    Desk["Desk computer [system]"] -->|"reads and writes bookings"| Calendar[("Hosted booking calendar [datastore]")]
    Calendar -->|"refuses a taken slot"| Desk
  ```
- **D4** Bookers get a confirmation by SMS
  - Because: [R5](#R5)
  - Instead of: an app notification
  - Trade-off: a small cost for each message
  ```mermaid
  flowchart TD
    Calendar[("Hosted booking calendar [datastore]")] -->|"sends confirmation"| SMS["SMS service [external]"]
    SMS -->|"texts"| Booker["Booker [person]"]
  ```
- **D5** Use a hosted calendar service instead of building a booking system
  - Because: [R3](#R3), [R7](#R7)
  - Instead of: a custom booking app with its own server
  - Trade-off: the centre depends on the service and its features
  ```mermaid
  flowchart TD
    Calendar[("Hosted booking calendar [datastore]")]
  ```

## Final diagram
```mermaid
flowchart TD
  Booker["Booker [person]"] -->|"calls or walks in"| Staff["Desk staff [person]"]
  Staff -->|"enters the booking"| Desk["Desk computer [system]"]
  Desk -->|"reads and writes bookings"| Calendar[("Hosted booking calendar [datastore]")]
  Calendar -->|"refuses a taken slot"| Desk
  Calendar -->|"sends confirmation"| SMS["SMS service [external]"]
  SMS -->|"texts"| Booker
```
