-- R1: Events by current device category and year-month.
SELECT D.Category, strftime('%Y-%m',E.TimeStamp) AS Month,
       COUNT(*) AS EventCount
FROM DEVICE D JOIN EVENT E ON D.DID=E.DID
GROUP BY D.Category, strftime('%Y-%m',E.TimeStamp)
ORDER BY Month, D.Category;

-- R2: Average of per-device reading counts, including zero-reading devices.
SELECT COUNT(*) AS DeviceCount,
       COALESCE(SUM(ReadingCount),0) AS TotalReadings,
       ROUND(COALESCE(AVG(ReadingCount),0),4) AS AverageReadingsPerDevice
FROM (SELECT D.DID, COUNT(R.ReadID) AS ReadingCount
      FROM DEVICE D LEFT JOIN READING R ON D.DID=R.DID
      GROUP BY D.DID) AS DeviceReadings;

-- R3: At most ten devices, with deterministic DID ordering for tied counts.
SELECT D.DID, D.DevName, D.Category, COUNT(E.EID) AS EventCount
FROM DEVICE D LEFT JOIN EVENT E ON D.DID=E.DID
GROUP BY D.DID,D.DevName,D.Category
ORDER BY EventCount DESC,D.DID ASC LIMIT 10;

-- R4: All customers tied for the highest total current monthly plan cost.
SELECT C.CID,C.Name,ROUND(SUM(P.Cost),2) AS MonthlyCost
FROM CUSTOMER C JOIN HUB H ON C.CID=H.CID
JOIN PLAN P ON H.PID=P.PID
GROUP BY C.CID,C.Name
HAVING SUM(P.Cost) = (
 SELECT MAX(CustomerCost)
 FROM (SELECT SUM(P2.Cost) AS CustomerCost
       FROM HUB H2 JOIN PLAN P2 ON H2.PID=P2.PID
       GROUP BY H2.CID) AS Costs)
ORDER BY C.CID;

-- R5: Number of automation rules per customer, including zero-rule customers.
SELECT C.CID,C.Name,COUNT(R.RID) AS RuleCount
FROM CUSTOMER C LEFT JOIN HUB H ON C.CID=H.CID
LEFT JOIN RULE R ON H.HID=R.HID
GROUP BY C.CID,C.Name ORDER BY C.CID;

-- R6 (additional): All customer costs, for the broad project billing requirement.
SELECT C.CID,C.Name,COUNT(H.HID) AS HubCount,
       ROUND(COALESCE(SUM(P.Cost),0),2) AS MonthlyCost
FROM CUSTOMER C LEFT JOIN HUB H ON C.CID=H.CID
LEFT JOIN PLAN P ON H.PID=P.PID
GROUP BY C.CID,C.Name ORDER BY MonthlyCost DESC,C.CID;

-- R7 (additional): Average monthly cost across customers.
SELECT ROUND(COALESCE(AVG(MonthlyCost),0),2) AS AverageMonthlyCost
FROM (SELECT C.CID,COALESCE(SUM(P.Cost),0) AS MonthlyCost
      FROM CUSTOMER C LEFT JOIN HUB H ON C.CID=H.CID
      LEFT JOIN PLAN P ON H.PID=P.PID GROUP BY C.CID) AS Costs;
