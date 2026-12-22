(define (problem small)
  (:domain drones)

  (:objects
    droneA - drone
    s2 s1 depot charging s3 sink - location
    kit1 - medkit
    b0 - level
  )

  (:init
    ;  Battery tables 
    (max-level b0)
    (battery-after b0 b0 b0)


    ;  Drone 
    (at droneA depot)  (battery droneA b0)  (empty droneA)

    ;  Accessibility & unlocking 
    (accessible s1)
    (accessible s2)
    (accessible s3)
    (accessible depot)
    (accessible charging)

    ;  Charger & supplies 
    (has-charger charging)
    (unlocks-by-inspection s2 sink)
    (supply-at kit1 depot)
    (needs kit1 s1)

    ;  Map: each edge needs 6 facts (both directions) 
    (connected depot s1) (connected s1 depot)
    (flight-cost s1 depot b0) (flight-cost depot s1 b0)
    (= (distance s1 depot) 1) (= (distance depot s1) 1)

    (connected depot charging) (connected charging depot)
    (flight-cost charging depot b0) (flight-cost depot charging b0)
    (= (distance charging depot) 1) (= (distance depot charging) 1) 

    (connected charging s3) (connected s3 charging)
    (flight-cost charging s3 b0) (flight-cost s3 charging b0)
    (= (distance charging s3) 1) (= (distance s3 charging) 1)
    
    (connected s1 s2) (connected s2 s1)
    (flight-cost s1 s2 b0) (flight-cost s2 s1 b0)
    (= (distance s1 s2) 1) (= (distance s2 s1) 1)

    ; Plan cost
    (= (total-cost) 0)
  )

  (:goal (and
    (not (accessible sink))
    (inspected s2)
    (inspected s3)
    (delivered kit1 s1)
  ))

  (:metric minimize (total-cost))
)