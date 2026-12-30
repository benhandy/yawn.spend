GRANT USAGE ON SCHEMA public TO reader_writer;
GRANT SELECT ON enterprise_recovery_root, django_migrations TO reader_writer;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO reader_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON auth_user, django_session, enterprise_workspace,
  enterprise_membership, enterprise_invitation, enterprise_revision, enterprise_importjob,
  enterprise_agentplan, enterprise_directorywatermark, enterprise_budgetwatch, enterprise_usagesource, enterprise_reviewcase TO reader_writer;
GRANT SELECT, INSERT, DELETE ON enterprise_budgetevent, enterprise_costreview,
  enterprise_briefissue, enterprise_closeevent, enterprise_caseevent, enterprise_caseresponse TO reader_writer;
GRANT SELECT, INSERT, DELETE ON enterprise_admission TO reader_writer;
GRANT SELECT, INSERT ON enterprise_audit TO reader_writer;
GRANT SELECT, INSERT ON enterprise_managedidentity TO reader_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON enterprise_deliverybox TO reader_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON enterprise_inboxobject TO reader_writer;
