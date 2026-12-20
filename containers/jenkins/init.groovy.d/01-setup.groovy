import jenkins.model.Jenkins
import hudson.model.User
import hudson.security.FullControlOnceLoggedInAuthorizationStrategy
import hudson.security.HudsonPrivateSecurityRealm
import hudson.util.Secret
import com.cloudbees.plugins.credentials.CredentialsScope
import com.cloudbees.plugins.credentials.SystemCredentialsProvider
import com.cloudbees.plugins.credentials.domains.Domain
import com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl
import org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import hudson.plugins.git.GitSCM
import hudson.plugins.git.BranchSpec

// Credentials are provisioned through the environment. There are no fallback
// development passwords or tokens in this script.
def requiredEnv = [
    'JENKINS_ADMIN_USER',
    'JENKINS_ADMIN_PASSWORD',
    'GITEA_ADMIN_USER',
    'GITEA_ADMIN_PASSWORD',
    'JENKINS_WEBHOOK_TOKEN',
    'POSTGRES_PASSWORD',
    'FORGEOPS_JWT_SECRET',
    'FORGEOPS_ADMIN_PASSWORD',
]
requiredEnv.each { name ->
    if (!System.getenv(name)) {
        throw new IllegalStateException("${name} is required; no default credentials are allowed")
    }
}

def jenkins = Jenkins.get()

// One executor is enough for this host (2 cores) and keeps builds predictable.
jenkins.setNumExecutors(1)

def adminUser = System.getenv('JENKINS_ADMIN_USER')
def adminPass = System.getenv('JENKINS_ADMIN_PASSWORD')
def giteaUser = System.getenv('GITEA_ADMIN_USER')
def giteaPass = System.getenv('GITEA_ADMIN_PASSWORD')
def webhookToken = System.getenv('JENKINS_WEBHOOK_TOKEN')

// Require a real login and give full control only to authenticated users.
def realm = new HudsonPrivateSecurityRealm(false)
def existingAdmin = User.getById(adminUser, false)
def adminDetails = existingAdmin?.getProperty(HudsonPrivateSecurityRealm.Details)
if (adminDetails == null || !adminDetails.isPasswordCorrect(adminPass)) {
    realm.createAccount(adminUser, adminPass)
}
jenkins.setSecurityRealm(realm)
def strategy = new FullControlOnceLoggedInAuthorizationStrategy()
strategy.setAllowAnonymousRead(false)
jenkins.setAuthorizationStrategy(strategy)
jenkins.setDisableRememberMe(true)

def store = SystemCredentialsProvider.getInstance().getStore()

// Keep the Gitea credential in sync with the environment-provided values.
def giteaCredential = store.getCredentials(Domain.global()).find { it.getId() == 'gitea-credentials' }
def giteaMatches = giteaCredential instanceof UsernamePasswordCredentialsImpl &&
    giteaCredential.getUsername() == giteaUser &&
    giteaCredential.getPassword().getPlainText() == giteaPass
if (!giteaMatches) {
    if (giteaCredential != null) {
        store.removeCredentials(Domain.global(), giteaCredential)
    }
    store.addCredentials(Domain.global(), new UsernamePasswordCredentialsImpl(
        CredentialsScope.GLOBAL,
        'gitea-credentials',
        'Local Gitea admin (environment-provided)',
        giteaUser,
        giteaPass
    ))
}

// The webhook token is stored as a Jenkins secret-text credential so the
// Jenkinsfile only references the credential ID, never the token value.
def webhookCredential = store.getCredentials(Domain.global()).find { it.getId() == 'forgeops-webhook-token' }
def webhookMatches = webhookCredential instanceof StringCredentialsImpl &&
    webhookCredential.getSecret().getPlainText() == webhookToken
if (!webhookMatches) {
    if (webhookCredential != null) {
        store.removeCredentials(Domain.global(), webhookCredential)
    }
    store.addCredentials(Domain.global(), new StringCredentialsImpl(
        CredentialsScope.GLOBAL,
        'forgeops-webhook-token',
        'Gitea webhook trigger token (environment-provided)',
        Secret.fromString(webhookToken)
    ))
}

def job = jenkins.getItem('forgeops-pipeline')
if (job == null) {
    job = jenkins.createProject(WorkflowJob.class, 'forgeops-pipeline')
}

def scm = new GitSCM("http://127.0.0.1:3001/${giteaUser}/ForgeOps.git")
scm.branches = [new BranchSpec('*/main')]
scm.userRemoteConfigs[0].credentialsId = 'gitea-credentials'
job.setDefinition(new CpsScmFlowDefinition(scm, 'ci/Jenkinsfile'))
job.save()

jenkins.save()
println 'Jenkins configured: 1 executor, authenticated admin, gitea-credentials, forgeops-webhook-token, forgeops-pipeline'
