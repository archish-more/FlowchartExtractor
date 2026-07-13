// FlowchartExtractor → Neo4j Cypher
// Source : Testing.pptx  |  4 slide(s)
// Generated : 2026-07-09

// ── Constraints (run once per database) ─────────────────────────────
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Activity) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Decision) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Event) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Subprocess) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Annotation) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:DataObject) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Actor)      REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Process)    REQUIRE n.id   IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Deck)       REQUIRE n.id   IS UNIQUE;

// ── Deck ────────────────────────────────────────────────────────────
MERGE (:Deck {id: 'Testing.pptx', source_file: 'Testing.pptx', slides: 4});
MATCH (d:Deck {id: 'Testing.pptx'})
SET d.legend = {'PSI': 'Pre-Shipment Inspection', 'MRP': 'Material Requirements Planning', 'PRs': 'Purchase Requisitions', 'NTP': 'Notice to Proceed', 'KRC': 'Key Reference Code', 'WBS': 'Work Breakdown Structure', 'BOM': 'Bill of Materials', 'PO': 'Purchase Order', 'PE': 'Production Engineering'};
MATCH (d:Deck {id: 'Testing.pptx'})
SET d.narrative = '1. The process starts in the Project lane, where a Purchase Order (PO) is created manually based on the Master Project Plan for FMI, while the Purchasing Department separately creates a manual PO for rejections. 2. Purchasing routes the PO through Supervisor approval and emails it to the Shipping Supplier along with a shared Notice to Proceed (NTP). 3. The Shipping Supplier emails confirmation of readiness for Pre-Shipment Inspection (PSI), and Purchasing acknowledges receipt. 4. Purchasing sends the request to the Quality Department, which performs and confirms completion of the PSI. 5. The Shipping Supplier issues a shipping notification; Purchasing receives it, attaches an Inbound Delivery Number to the shipment, and records the PO in SAP. 6. Material Control executes the Receiving Process and the flow ends, with terminator "A" carrying the process to slide 2 for payment. 7. On slide 2, the Shipping Supplier lane decides the Type of Payment: non-milestone invoices go directly to Accounting, while milestone invoices route through Purchasing and Project. 8. For milestone invoices, Purchasing verifies against the Goods Receipt while Project receives the invoice with a Project Letter, checks it against the Milestone Achievement Checklist, and holds payment until the milestone is achieved. 9. Once Project signs approval, Purchasing sends a Payment Control Sheet and Payment Request Form to Accounting, which processes payment (applying a Credit Memo where applicable) and the flow ends. 10. In a parallel track on slide 3, Purchasing contacts suppliers for consignment parts and the Shipping Supplier accepts the requisition. 11. Purchasing notifies Production Engineering (PE) to update the network; PE creates a Vendor Material Master for the additional parts and updates the Work Breakdown Structure (WBS) and Bill of Materials (BOM) assignment in SAP, ending that sub-branch. 12. Purchasing creates a new PO manually in SAP, and the PSI cycle repeats: the Shipping Supplier confirms readiness, Purchasing acknowledges, Quality confirms PSI completion, and an Inbound Delivery Number is attached to the shipment. 13. Purchasing submits a Freight Request, and the Shipping Supplier decides where to Ship To, routing the shipment either to the Receiving Supplier (terminator "C") or through Material Control\'s Receiving Process to end the flow. 14. Terminators "B" (Shipping Supplier) and "C" (Receiving Supplier) both carry the process forward to slide 4. 15. On slide 4, the Receiving Supplier receives the shipment, performs a Quality Check of incoming parts, and informs the Key Reference Code (KRC) contact, prompting Purchasing to receive confirmation. 16. Via link "B," the Shipping Supplier sends an invoice to Accounting, and the Type of Payment decision again splits milestone versus non-milestone handling. 17. For milestone invoices, Purchasing verifies against the Confirmation, Project verifies the invoice, Project Letter, and Milestone Achievement Checklist, holds payment until the milestone is achieved, and signs approval. 18. Purchasing sends the Payment Control Sheet and Payment Request Form to Accounting, which processes payment, applies credit for future invoices if a Credit Memo applies, and the process ends.';

// ── DataObject nodes ─────────────────────────────────────────────────
MERGE (:DataObject {name: 'SAP', type: 'system'});

// ── Slide 1 ───────────────────────────────────────────────────────
MERGE (:Process {id: 'slide_1', name: 'Slide 1', slide: 1});
MERGE (:Actor {name: 'Purchasing Department', type: 'department'});
MERGE (:Actor {name: 'Quality Department', type: 'department'});
MERGE (:Actor {name: 'Material Control', type: 'department'});
MERGE (:Actor {name: 'Production Engineering', type: 'department'});
MERGE (:Actor {name: 'Shipping Supplier', type: 'external_party'});
MERGE (:Actor {name: 'Receiving Supplier', type: 'external_party'});
MERGE (:Actor {name: 'Project', type: 'department'});
MERGE (:Actor {name: 'System / Extract', type: 'system'});
MERGE (:Actor {name: 'Accounting', type: 'department'});

MERGE (:Activity {id: '1.333', name: 'Supplier Send Email Ready for PSI', performer: 'Shipping Supplier', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.9', name: 'Get Acknowledgement', performer: 'Shipping Supplier', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.270', name: 'Shipping Notification', performer: 'Shipping Supplier', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.19', name: 'Inbound Delivery No. Attached to Shipment', performer: 'Shipping Supplier', slide: 1, is_start: false, is_end: false});
MERGE (n:DataObject {name: 'SAP'})
  ON CREATE SET n.type = 'system', n.performer = 'System / Extract';
MERGE (:Annotation {id: '1.341', name: 'Purchase Order', performer: 'System / Extract', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.272', name: 'PO Created Manually Based on Master Project Plan for Rejections', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.274', name: 'PO Approval by  Supervisor', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.285', name: 'Send PO via Email to Supplier (shared NTP)', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.338', name: 'Purchasing Send to Quality Team to Perform PSI', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.347', name: 'Upon receipt of Packing List, Inbound, Delivery No. Created by Purchasing dept.', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.43', name: 'Receive Shipping Notification from Supplier', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.262', name: 'Quality Team Confirm Completion of PSI', performer: 'Quality Department', slide: 1, is_start: false, is_end: false});
MERGE (:Annotation {id: '1.3', name: 'MRP not considered No PRs', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Annotation {id: '1.44', name: 'PSI Request PSI Inspection PSI ticket', performer: 'Quality Department', slide: 1, is_start: false, is_end: false});
MERGE (:Annotation {id: '1.276', name: 'Freight Request', performer: 'Purchasing Department', slide: 1, is_start: false, is_end: false});
MERGE (:Subprocess {id: '1.283', name: 'Receiving Process', performer: 'Material Control', slide: 1, is_start: false, is_end: false});
MERGE (:Event {id: '1.26', name: 'Start', event_type: 'start', performer: 'Purchasing Department', slide: 1, is_start: true, is_end: false});
MERGE (:Event {id: '1.25', name: 'End', event_type: 'end', performer: 'Material Control', slide: 1, is_start: false, is_end: true});
MERGE (:Annotation {id: '1.2', name: 'Accounting', slide: 1, is_start: false, is_end: false});
MERGE (:Event {id: '1.7', name: 'A', event_type: 'intermediate', performer: 'Shipping Supplier', slide: 1, is_start: false, is_end: false});
MERGE (:Activity {id: '1.23', name: 'PO Created Manually Based on Master Project Plan for FMI', performer: 'Project', slide: 1, is_start: false, is_end: false});
MERGE (:Annotation {id: '1.24', name: 'MRP not considered No PRs', performer: 'Project', slide: 1, is_start: false, is_end: false});
MERGE (:Event {id: '1.29', name: 'Start', event_type: 'start', performer: 'Project', slide: 1, is_start: true, is_end: false});
MERGE (:Annotation {id: '1.57', name: 'KRC', slide: 1, is_start: false, is_end: false});

// Structural relationships
MATCH (a:Activity {id: '1.333'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.333'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.9'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.9'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.270'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.270'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.19'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.19'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:DataObject {name: 'SAP'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:DataObject {name: 'SAP'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '1.341'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '1.341'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.272'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.272'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.274'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.274'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.285'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.285'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.338'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.338'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.347'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.347'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.43'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.43'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.262'})
MATCH (act:Actor {name: 'Quality Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.262'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '1.3'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '1.3'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '1.44'})
MATCH (act:Actor {name: 'Quality Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '1.44'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '1.276'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '1.276'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Subprocess {id: '1.283'})
MATCH (act:Actor {name: 'Material Control'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Subprocess {id: '1.283'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '1.26'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '1.26'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '1.25'})
MATCH (act:Actor {name: 'Material Control'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '1.25'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '1.2'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '1.7'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '1.7'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '1.23'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '1.23'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '1.24'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '1.24'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '1.29'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '1.29'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '1.57'})
MATCH (p:Process {id: 'slide_1'})
MERGE (a)-[:PART_OF]->(p);

// Flow edges
MATCH (activity:Activity {id: '1.270'})
MATCH (activity:Activity {id: '1.43'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.285'})
MATCH (activity:Activity {id: '1.9'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.9'})
MATCH (activity:Activity {id: '1.333'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.333'})
MATCH (activity:Activity {id: '1.338'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.19'})
MATCH (activity:Activity {id: '1.270'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.347'})
MATCH (activity:Activity {id: '1.19'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.272'})
MATCH (dataobject:DataObject {name: 'SAP'})
MERGE (activity)-[:FLOWS_TO]->(dataobject);
MATCH (activity:Activity {id: '1.272'})
MATCH (activity:Activity {id: '1.274'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.338'})
MATCH (activity:Activity {id: '1.262'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.262'})
MATCH (activity:Activity {id: '1.347'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.274'})
MATCH (activity:Activity {id: '1.285'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.43'})
MATCH (subprocess:Subprocess {id: '1.283'})
MERGE (activity)-[:FLOWS_TO]->(subprocess);
MATCH (event:Event {id: '1.26'})
MATCH (activity:Activity {id: '1.272'})
MERGE (event)-[:FLOWS_TO]->(activity);
MATCH (subprocess:Subprocess {id: '1.283'})
MATCH (event:Event {id: '1.25'})
MERGE (subprocess)-[:FLOWS_TO]->(event);
MATCH (activity:Activity {id: '1.270'})
MATCH (event:Event {id: '1.7'})
MERGE (activity)-[:FLOWS_TO]->(event);
MATCH (event:Event {id: '1.29'})
MATCH (activity:Activity {id: '1.23'})
MERGE (event)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '1.23'})
MATCH (activity:Activity {id: '1.274'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (ev:Event {id: '1.26'})
MATCH (activity:Activity {id: '1.272'})
MERGE (ev)-[:TRIGGERS]->(activity);
MATCH (ev:Event {id: '1.29'})
MATCH (activity:Activity {id: '1.23'})
MERGE (ev)-[:TRIGGERS]->(activity);

// ── Slide 2 ───────────────────────────────────────────────────────
MERGE (:Process {id: 'slide_2', name: 'Slide 2', slide: 2});
MERGE (:Actor {name: 'System / Extract', type: 'system'});
MERGE (:Actor {name: 'Shipping Supplier', type: 'external_party'});
MERGE (:Actor {name: 'Receiving Supplier', type: 'external_party'});
MERGE (:Actor {name: 'Purchasing Department', type: 'department'});
MERGE (:Actor {name: 'Quality Department', type: 'department'});
MERGE (:Actor {name: 'Material Control', type: 'department'});
MERGE (:Actor {name: 'Production Engineering', type: 'department'});
MERGE (:Actor {name: 'Accounting', type: 'department'});
MERGE (:Actor {name: 'Project', type: 'department'});

MERGE (:Event {id: '2.26', name: 'A', event_type: 'start', performer: 'Shipping Supplier', slide: 2, is_start: true, is_end: false});
MERGE (:Activity {id: '2.37', name: 'Send Invoice', performer: 'Shipping Supplier', slide: 2, is_start: false, is_end: false});
MERGE (:Annotation {id: '2.24', name: 'KRC', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.38', name: 'Receive Invoice via Mail / Email', performer: 'Accounting', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.279', name: 'Verify Milestone Invoice against Goods Receipt for Payment Eligibility', performer: 'Purchasing Department', slide: 2, is_start: false, is_end: false});
MERGE (:Decision {id: '2.286', name: 'Milestone Achieved?', performer: 'Project', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.289', name: 'Hold till and Release after Milestone Achievement', performer: 'Project', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.307', name: 'Receive Payment Control Sheet and Payment Request Form', performer: 'Accounting', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.313', name: 'Process Payment', performer: 'Accounting', slide: 2, is_start: false, is_end: false});
MERGE (:Event {id: '2.336', name: 'End', event_type: 'end', performer: 'Accounting', slide: 2, is_start: false, is_end: true});
MERGE (:Annotation {id: '2.2', name: 'No', performer: 'Project', slide: 2, is_start: false, is_end: false});
MERGE (:Annotation {id: '2.3', name: 'Yes', performer: 'Project', slide: 2, is_start: false, is_end: false});
MERGE (:Decision {id: '2.11', name: 'Type of Payment', performer: 'Shipping Supplier', slide: 2, is_start: false, is_end: false});
MERGE (:Annotation {id: '2.60', name: 'Milestone (Advance Payment / Retention)', performer: 'Receiving Supplier', slide: 2, is_start: false, is_end: false});
MERGE (:Annotation {id: '2.62', name: 'Milestone (Delivery)', performer: 'Receiving Supplier', slide: 2, is_start: false, is_end: false});
MERGE (:Annotation {id: '2.63', name: 'Not Milestone', performer: 'Receiving Supplier', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.276', name: 'Create and Send Payment Control Sheet and Payment Request Form to Accounting', performer: 'Purchasing Department', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.329', name: 'Receive Milestone Invoice via Email', performer: 'Purchasing Department', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.355', name: 'Receive Milestone Invoice and Project Letter', performer: 'Project', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.356', name: 'Verify Milestone Invoice / Project Letter / Milestone Achievement Checklist', performer: 'Project', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.394', name: 'Sign for Approval of Payment', performer: 'Project', slide: 2, is_start: false, is_end: false});
MERGE (:Decision {id: '2.445', name: 'If with Credit Memo', performer: 'Accounting', slide: 2, is_start: false, is_end: false});
MERGE (:Activity {id: '2.454', name: 'Apply Credit for Future Invoices', performer: 'Accounting', slide: 2, is_start: false, is_end: false});

// Structural relationships
MATCH (a:Event {id: '2.26'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '2.26'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.37'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.37'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '2.24'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.38'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.38'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.279'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.279'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Decision {id: '2.286'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Decision {id: '2.286'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.289'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.289'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.307'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.307'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.313'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.313'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '2.336'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '2.336'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '2.2'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '2.2'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '2.3'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '2.3'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Decision {id: '2.11'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Decision {id: '2.11'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '2.60'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '2.60'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '2.62'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '2.62'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '2.63'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '2.63'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.276'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.276'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.329'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.329'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.355'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.355'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.356'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.356'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.394'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.394'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Decision {id: '2.445'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Decision {id: '2.445'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '2.454'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '2.454'})
MATCH (p:Process {id: 'slide_2'})
MERGE (a)-[:PART_OF]->(p);

// Flow edges
MATCH (event:Event {id: '2.26'})
MATCH (activity:Activity {id: '2.37'})
MERGE (event)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.38'})
MATCH (activity:Activity {id: '2.313'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.279'})
MATCH (activity:Activity {id: '2.276'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '2.286'})
MATCH (activity:Activity {id: '2.289'})
MERGE (decision)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '2.286'})
MATCH (activity:Activity {id: '2.394'})
MERGE (decision)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.289'})
MATCH (decision:Decision {id: '2.286'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (activity:Activity {id: '2.307'})
MATCH (activity:Activity {id: '2.313'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.313'})
MATCH (decision:Decision {id: '2.445'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (activity:Activity {id: '2.37'})
MATCH (decision:Decision {id: '2.11'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (decision:Decision {id: '2.11'})
MATCH (activity:Activity {id: '2.329'})
MERGE (decision)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '2.11'})
MATCH (activity:Activity {id: '2.38'})
MERGE (decision)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.329'})
MATCH (activity:Activity {id: '2.279'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '2.11'})
MATCH (activity:Activity {id: '2.355'})
MERGE (decision)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.355'})
MATCH (activity:Activity {id: '2.356'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.356'})
MATCH (decision:Decision {id: '2.286'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (activity:Activity {id: '2.394'})
MATCH (activity:Activity {id: '2.276'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '2.276'})
MATCH (activity:Activity {id: '2.307'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '2.445'})
MATCH (event:Event {id: '2.336'})
MERGE (decision)-[:BRANCHES_TO {condition: 'No'}]->(event);
MATCH (decision:Decision {id: '2.445'})
MATCH (activity:Activity {id: '2.454'})
MERGE (decision)-[:BRANCHES_TO {condition: 'Yes'}]->(activity);
MATCH (activity:Activity {id: '2.454'})
MATCH (event:Event {id: '2.336'})
MERGE (activity)-[:FLOWS_TO]->(event);
MATCH (ev:Event {id: '2.26'})
MATCH (activity:Activity {id: '2.37'})
MERGE (ev)-[:TRIGGERS]->(activity);

// ── Slide 3 ───────────────────────────────────────────────────────
MERGE (:Process {id: 'slide_3', name: 'Slide 3', slide: 3});
MERGE (:Actor {name: 'System / Extract', type: 'system'});
MERGE (:Actor {name: 'Shipping Supplier', type: 'external_party'});
MERGE (:Actor {name: 'Receiving Supplier', type: 'external_party'});
MERGE (:Actor {name: 'Purchasing Department', type: 'department'});
MERGE (:Actor {name: 'Quality Department', type: 'department'});
MERGE (:Actor {name: 'Material Control', type: 'department'});
MERGE (:Actor {name: 'Production Engineering', type: 'department'});
MERGE (:Actor {name: 'Project', type: 'department'});
MERGE (:Actor {name: 'Accounting', type: 'department'});

MERGE (:Activity {id: '3.274', name: 'Contact Suppliers for Consignment Parts', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Event {id: '3.26', name: 'Start', event_type: 'start', performer: 'Purchasing Department', slide: 3, is_start: true, is_end: false});
MERGE (:Activity {id: '3.13', name: 'Accept Requisition', performer: 'Shipping Supplier', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.15', name: 'Create Vendor Material Master for Additional Parts', performer: 'Production Engineering', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.17', name: 'Notify PE to Update Network', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.37', name: 'Update WBS and BOM Assignment', performer: 'Production Engineering', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.284', name: 'Create Purchase Order Manually', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Event {id: '3.290', name: 'End', event_type: 'end', performer: 'Production Engineering', slide: 3, is_start: false, is_end: true});
MERGE (n:DataObject {name: 'SAP'})
  ON CREATE SET n.type = 'system', n.performer = 'System / Extract';
MERGE (:Annotation {id: '3.299', name: 'Material Master', performer: 'System / Extract', slide: 3, is_start: false, is_end: false});
MERGE (n:DataObject {name: 'SAP'})
  ON CREATE SET n.type = 'system', n.performer = 'System / Extract';
MERGE (:Annotation {id: '3.304', name: 'WBS', performer: 'System / Extract', slide: 3, is_start: false, is_end: false});
MERGE (n:DataObject {name: 'SAP'})
  ON CREATE SET n.type = 'system', n.performer = 'System / Extract';
MERGE (:Annotation {id: '3.306', name: 'BOM', performer: 'System / Extract', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.31', name: 'Supplier Send Email Ready for PSI', performer: 'Shipping Supplier', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.35', name: 'Get Acknowledgement', performer: 'Shipping Supplier', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.45', name: 'Inbound Delivery No. Attached to Shipment', performer: 'Shipping Supplier', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.47', name: 'PO Approval with Supervisor  Manager', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.48', name: 'Send PO via Email to Supplier ​(shared NTP)​', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.51', name: 'Purchasing Send to Quality Team to Perform PSI', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.52', name: 'Upon receipt of Packing list, Inbound Delivery No. Created by Purchasing dept.', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.56', name: 'Receive Shipping Notification from Supplier', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.59', name: 'Quality Team Confirm Completion of PSI', performer: 'Quality Department', slide: 3, is_start: false, is_end: false});
MERGE (:Annotation {id: '3.62', name: 'PSI Request PSI Inspection PSI ticket', performer: 'Material Control', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.257', name: 'Freight Request', performer: 'Purchasing Department', slide: 3, is_start: false, is_end: false});
MERGE (:Activity {id: '3.261', name: 'Receiving Process', performer: 'Material Control', slide: 3, is_start: false, is_end: false});
MERGE (:Event {id: '3.270', name: 'End', event_type: 'end', performer: 'Material Control', slide: 3, is_start: false, is_end: true});
MERGE (:Decision {id: '3.291', name: 'Ship To?', performer: 'Shipping Supplier', slide: 3, is_start: false, is_end: false});
MERGE (:Event {id: '3.327', name: 'C', event_type: 'intermediate', performer: 'Receiving Supplier', slide: 3, is_start: false, is_end: false});
MERGE (n:DataObject {name: 'SAP'})
  ON CREATE SET n.type = 'system', n.performer = 'System / Extract';
MERGE (:Annotation {id: '3.337', name: 'Purchase Order', performer: 'System / Extract', slide: 3, is_start: false, is_end: false});
MERGE (:Event {id: '3.19', name: 'B', event_type: 'intermediate', performer: 'Shipping Supplier', slide: 3, is_start: false, is_end: false});
MERGE (:Annotation {id: '3.63', name: 'KRC', slide: 3, is_start: false, is_end: false});

// Structural relationships
MATCH (a:Activity {id: '3.274'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.274'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '3.26'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '3.26'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.13'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.13'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.15'})
MATCH (act:Actor {name: 'Production Engineering'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.15'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.17'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.17'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.37'})
MATCH (act:Actor {name: 'Production Engineering'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.37'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.284'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.284'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '3.290'})
MATCH (act:Actor {name: 'Production Engineering'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '3.290'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:DataObject {name: 'SAP'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:DataObject {name: 'SAP'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '3.299'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '3.299'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:DataObject {name: 'SAP'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:DataObject {name: 'SAP'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '3.304'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '3.304'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:DataObject {name: 'SAP'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:DataObject {name: 'SAP'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '3.306'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '3.306'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.31'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.31'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.35'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.35'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.45'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.45'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.47'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.47'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.48'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.48'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.51'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.51'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.52'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.52'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.56'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.56'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.59'})
MATCH (act:Actor {name: 'Quality Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.59'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '3.62'})
MATCH (act:Actor {name: 'Material Control'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '3.62'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.257'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.257'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '3.261'})
MATCH (act:Actor {name: 'Material Control'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '3.261'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '3.270'})
MATCH (act:Actor {name: 'Material Control'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '3.270'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Decision {id: '3.291'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Decision {id: '3.291'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '3.327'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '3.327'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:DataObject {name: 'SAP'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:DataObject {name: 'SAP'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '3.337'})
MATCH (act:Actor {name: 'System / Extract'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '3.337'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '3.19'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '3.19'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '3.63'})
MATCH (p:Process {id: 'slide_3'})
MERGE (a)-[:PART_OF]->(p);

// Flow edges
MATCH (event:Event {id: '3.26'})
MATCH (activity:Activity {id: '3.274'})
MERGE (event)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.274'})
MATCH (activity:Activity {id: '3.13'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.17'})
MATCH (activity:Activity {id: '3.15'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.15'})
MATCH (activity:Activity {id: '3.37'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.37'})
MATCH (event:Event {id: '3.290'})
MERGE (activity)-[:FLOWS_TO]->(event);
MATCH (activity:Activity {id: '3.13'})
MATCH (activity:Activity {id: '3.17'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.284'})
MATCH (activity:Activity {id: '3.47'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.17'})
MATCH (activity:Activity {id: '3.284'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.15'})
MATCH (dataobject:DataObject {name: 'SAP'})
MERGE (activity)-[:FLOWS_TO]->(dataobject);
MATCH (activity:Activity {id: '3.37'})
MATCH (dataobject:DataObject {name: 'SAP'})
MERGE (activity)-[:FLOWS_TO]->(dataobject);
MATCH (activity:Activity {id: '3.37'})
MATCH (dataobject:DataObject {name: 'SAP'})
MERGE (activity)-[:FLOWS_TO]->(dataobject);
MATCH (activity:Activity {id: '3.48'})
MATCH (activity:Activity {id: '3.35'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.35'})
MATCH (activity:Activity {id: '3.31'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.31'})
MATCH (activity:Activity {id: '3.51'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.45'})
MATCH (decision:Decision {id: '3.291'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (activity:Activity {id: '3.52'})
MATCH (activity:Activity {id: '3.45'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.51'})
MATCH (activity:Activity {id: '3.59'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.59'})
MATCH (activity:Activity {id: '3.52'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.47'})
MATCH (activity:Activity {id: '3.48'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.257'})
MATCH (activity:Activity {id: '3.261'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '3.261'})
MATCH (event:Event {id: '3.270'})
MERGE (activity)-[:FLOWS_TO]->(event);
MATCH (decision:Decision {id: '3.291'})
MATCH (event:Event {id: '3.327'})
MERGE (decision)-[:BRANCHES_TO {condition: 'Supplier'}]->(event);
MATCH (decision:Decision {id: '3.291'})
MATCH (activity:Activity {id: '3.56'})
MERGE (decision)-[:BRANCHES_TO {condition: 'KRC'}]->(activity);
MATCH (activity:Activity {id: '3.284'})
MATCH (dataobject:DataObject {name: 'SAP'})
MERGE (activity)-[:FLOWS_TO]->(dataobject);
MATCH (activity:Activity {id: '3.45'})
MATCH (event:Event {id: '3.19'})
MERGE (activity)-[:FLOWS_TO]->(event);
MATCH (ev:Event {id: '3.26'})
MATCH (activity:Activity {id: '3.274'})
MERGE (ev)-[:TRIGGERS]->(activity);

// ── Slide 4 ───────────────────────────────────────────────────────
MERGE (:Process {id: 'slide_4', name: 'Slide 4', slide: 4});
MERGE (:Actor {name: 'Shipping Supplier', type: 'external_party'});
MERGE (:Actor {name: 'Receiving Supplier', type: 'external_party'});
MERGE (:Actor {name: 'System / Extract', type: 'system'});
MERGE (:Actor {name: 'Purchasing Department', type: 'department'});
MERGE (:Actor {name: 'Quality Department', type: 'department'});
MERGE (:Actor {name: 'Material Control', type: 'department'});
MERGE (:Actor {name: 'Production Engineering', type: 'department'});
MERGE (:Actor {name: 'Project', type: 'department'});
MERGE (:Actor {name: 'Accounting', type: 'department'});

MERGE (:Event {id: '4.26', name: 'C', event_type: 'intermediate', performer: 'Receiving Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.5', name: 'Receive Shipment', performer: 'Receiving Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.19', name: 'Quality Check of Incoming Parts', performer: 'Receiving Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.29', name: 'Inform KRC', performer: 'Receiving Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.32', name: 'Receive Confirmation', performer: 'Purchasing Department', slide: 4, is_start: false, is_end: false});
MERGE (:Event {id: '4.53', name: 'B', event_type: 'intermediate', performer: 'Shipping Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.58', name: 'Send Invoice', performer: 'Shipping Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Annotation {id: '4.15', name: 'KRC', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.446', name: 'Receive Invoice via Mail / Email', performer: 'Accounting', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.448', name: 'Verify Milestone Invoice against Confirmation for Payment Eligibility', performer: 'Purchasing Department', slide: 4, is_start: false, is_end: false});
MERGE (:Decision {id: '4.449', name: 'Milestone Achieved?', performer: 'Project', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.451', name: 'Hold till and Release after Milestone Achievement', performer: 'Project', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.455', name: 'Receive Payment Control Sheet and Payment Request Form', performer: 'Accounting', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.456', name: 'Process Payment', performer: 'Accounting', slide: 4, is_start: false, is_end: false});
MERGE (:Event {id: '4.459', name: 'End', event_type: 'end', performer: 'Accounting', slide: 4, is_start: false, is_end: true});
MERGE (:Decision {id: '4.462', name: 'Type of Payment', performer: 'Shipping Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Annotation {id: '4.465', name: 'Milestone (Advance Payment / Retention)', performer: 'Receiving Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Annotation {id: '4.466', name: 'Milestone (Delivery)', performer: 'Receiving Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Annotation {id: '4.467', name: 'Not Milestone', performer: 'Receiving Supplier', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.468', name: 'Create and Send Payment Control Sheet and Payment Request Form to Accounting', performer: 'Purchasing Department', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.469', name: 'Receive Milestone Invoice via Email', performer: 'Purchasing Department', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.472', name: 'Receive Milestone Invoice and Project Letter', performer: 'Project', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.473', name: 'Verify Milestone Invoice / Project Letter / Milestone Achievement Checklist', performer: 'Project', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.476', name: 'Sign for Approval of Payment', performer: 'Project', slide: 4, is_start: false, is_end: false});
MERGE (:Decision {id: '4.479', name: 'If with Credit Memo', performer: 'Accounting', slide: 4, is_start: false, is_end: false});
MERGE (:Activity {id: '4.483', name: 'Apply Credit for Future Invoices', performer: 'Accounting', slide: 4, is_start: false, is_end: false});

// Structural relationships
MATCH (a:Event {id: '4.26'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '4.26'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.5'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.5'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.19'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.19'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.29'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.29'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.32'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.32'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '4.53'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '4.53'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.58'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.58'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '4.15'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.446'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.446'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.448'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.448'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Decision {id: '4.449'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Decision {id: '4.449'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.451'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.451'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.455'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.455'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.456'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.456'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Event {id: '4.459'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Event {id: '4.459'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Decision {id: '4.462'})
MATCH (act:Actor {name: 'Shipping Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Decision {id: '4.462'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '4.465'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '4.465'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '4.466'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '4.466'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Annotation {id: '4.467'})
MATCH (act:Actor {name: 'Receiving Supplier'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Annotation {id: '4.467'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.468'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.468'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.469'})
MATCH (act:Actor {name: 'Purchasing Department'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.469'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.472'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.472'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.473'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.473'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.476'})
MATCH (act:Actor {name: 'Project'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.476'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Decision {id: '4.479'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Decision {id: '4.479'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);
MATCH (a:Activity {id: '4.483'})
MATCH (act:Actor {name: 'Accounting'})
MERGE (a)-[:PERFORMED_BY]->(act);
MATCH (a:Activity {id: '4.483'})
MATCH (p:Process {id: 'slide_4'})
MERGE (a)-[:PART_OF]->(p);

// Flow edges
MATCH (event:Event {id: '4.26'})
MATCH (activity:Activity {id: '4.5'})
MERGE (event)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.5'})
MATCH (activity:Activity {id: '4.19'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.19'})
MATCH (activity:Activity {id: '4.29'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (event:Event {id: '4.53'})
MATCH (activity:Activity {id: '4.58'})
MERGE (event)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.58'})
MATCH (decision:Decision {id: '4.462'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (activity:Activity {id: '4.32'})
MATCH (activity:Activity {id: '4.448'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.446'})
MATCH (activity:Activity {id: '4.456'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.448'})
MATCH (activity:Activity {id: '4.468'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '4.449'})
MATCH (activity:Activity {id: '4.451'})
MERGE (decision)-[:BRANCHES_TO {condition: 'No'}]->(activity);
MATCH (decision:Decision {id: '4.449'})
MATCH (activity:Activity {id: '4.476'})
MERGE (decision)-[:BRANCHES_TO {condition: 'Yes'}]->(activity);
MATCH (activity:Activity {id: '4.451'})
MATCH (decision:Decision {id: '4.449'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (activity:Activity {id: '4.455'})
MATCH (activity:Activity {id: '4.456'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.456'})
MATCH (decision:Decision {id: '4.479'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (decision:Decision {id: '4.462'})
MATCH (activity:Activity {id: '4.469'})
MERGE (decision)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '4.462'})
MATCH (activity:Activity {id: '4.446'})
MERGE (decision)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.469'})
MATCH (activity:Activity {id: '4.448'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.472'})
MATCH (activity:Activity {id: '4.473'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.473'})
MATCH (decision:Decision {id: '4.449'})
MERGE (activity)-[:FLOWS_TO]->(decision);
MATCH (activity:Activity {id: '4.476'})
MATCH (activity:Activity {id: '4.468'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (activity:Activity {id: '4.468'})
MATCH (activity:Activity {id: '4.455'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '4.479'})
MATCH (event:Event {id: '4.459'})
MERGE (decision)-[:BRANCHES_TO {condition: 'No'}]->(event);
MATCH (decision:Decision {id: '4.479'})
MATCH (activity:Activity {id: '4.483'})
MERGE (decision)-[:BRANCHES_TO {condition: 'Yes'}]->(activity);
MATCH (activity:Activity {id: '4.483'})
MATCH (event:Event {id: '4.459'})
MERGE (activity)-[:FLOWS_TO]->(event);
MATCH (activity:Activity {id: '4.29'})
MATCH (activity:Activity {id: '4.32'})
MERGE (activity)-[:FLOWS_TO]->(activity);
MATCH (decision:Decision {id: '4.462'})
MATCH (activity:Activity {id: '4.472'})
MERGE (decision)-[:FLOWS_TO]->(activity);

// ── Cross-slide connections ──────────────────────────────────────
MATCH (p1:Process {id: 'slide_3'})
MATCH (p2:Process {id: 'slide_4'})
MERGE (p1)-[:CONTINUES_TO {label: 'C'}]->(p2);
MATCH (a {id: '3.327'})
MATCH (b {id: '4.26'})
MERGE (a)-[:CONTINUES_TO {label: 'C'}]->(b);
MATCH (p1:Process {id: 'slide_3'})
MATCH (p2:Process {id: 'slide_4'})
MERGE (p1)-[:CONTINUES_TO {label: 'B'}]->(p2);
MATCH (a {id: '3.19'})
MATCH (b {id: '4.53'})
MERGE (a)-[:CONTINUES_TO {label: 'B'}]->(b);
MATCH (p1:Process {id: 'slide_1'})
MATCH (p2:Process {id: 'slide_2'})
MERGE (p1)-[:CONTINUES_TO {label: 'A'}]->(p2);
MATCH (a {id: '1.7'})
MATCH (b {id: '2.26'})
MERGE (a)-[:CONTINUES_TO {label: 'A'}]->(b);

// ── Process → Deck ───────────────────────────────────────────────────
MATCH (p:Process {id: 'slide_1'})
MATCH (d:Deck {id: 'Testing.pptx'})
MERGE (p)-[:PART_OF]->(d);
MATCH (p:Process {id: 'slide_2'})
MATCH (d:Deck {id: 'Testing.pptx'})
MERGE (p)-[:PART_OF]->(d);
MATCH (p:Process {id: 'slide_3'})
MATCH (d:Deck {id: 'Testing.pptx'})
MERGE (p)-[:PART_OF]->(d);
MATCH (p:Process {id: 'slide_4'})
MATCH (d:Deck {id: 'Testing.pptx'})
MERGE (p)-[:PART_OF]->(d);
