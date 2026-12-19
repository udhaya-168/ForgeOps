import jenkins.model.Jenkins
import hudson.security.AuthorizationStrategy
import hudson.security.HudsonPrivateSecurityRealm
import com.cloudbees.plugins.credentials.CredentialsScope
import com.cloudbees.plugins.credentials.SystemCredentialsProvider
import com.cloudbees.plugins.credentials.domains.Domain
import com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import hudson.plugins.git.GitSCM
import hudson.plugins.git.BranchSpec

def jenkins = Jenkins.get()

// One executor is enough for this host (2 cores) and keeps builds predictable.
jenkins.setNumExecutors(1)

// Local development only: no login wall, and the pipeline is the only job.
jenkins.setSecurityRealm(new HudsonPrivateSecurityRealm(false))
jenkins.setAuthorizationStrategy(new AuthorizationStrategy.Unsecured())

def giteaUser = System.getenv('GITEA_ADMIN_USER') ?: 'forgeopsadmin'
def giteaPass = System.getenv('GITEA_ADMIN_PASSWORD') ?: 'local-dev-password'

def store = SystemCredentialsProvider.getInstance().getStore()
def existing = store.getCredentials(Domain.global()).find { it.getId() == 'gitea-credentials' }
if (existing == null) {
    store.addCredentials(Domain.global(), new UsernamePasswordCredentialsImpl(
        CredentialsScope.GLOBAL,
        'gitea-credentials',
        'Local Gitea admin (development only)',
        giteaUser,
        giteaPass
    ))
}

def job = jenkins.getItem('forgeops-pipeline')
if (job == null) {
    job = jenkins.createProject(WorkflowJob.class, 'forgeops-pipeline')
}

def scm = new GitSCM('http://127.0.0.1:3001/forgeopsadmin/ForgeOps.git')
scm.branches = [new BranchSpec('*/main')]
scm.userRemoteConfigs[0].credentialsId = 'gitea-credentials'
job.setDefinition(new CpsScmFlowDefinition(scm, 'ci/Jenkinsfile'))
job.save()

jenkins.save()
println 'Jenkins configured: 1 executor, gitea-credentials, forgeops-pipeline'
