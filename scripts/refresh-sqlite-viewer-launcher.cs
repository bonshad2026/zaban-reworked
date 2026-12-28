using System;
using System.Diagnostics;
using System.IO;

internal static class RefreshSqliteViewerLauncher
{
    private static void RunDocker(string projectDirectory, string arguments)
    {
        ProcessStartInfo startInfo = new ProcessStartInfo("docker.exe", arguments);
        startInfo.WorkingDirectory = projectDirectory;
        startInfo.UseShellExecute = false;
        using (Process process = Process.Start(startInfo))
        {
            process.WaitForExit();
            if (process.ExitCode != 0)
                throw new InvalidOperationException("Docker command failed. Check that the project backend is running and uses SQLite.");
        }
    }

    private static int Main()
    {
        string projectDirectory = AppDomain.CurrentDomain.BaseDirectory;
        string snapshot = Path.Combine(projectDirectory, "zaban-copy.sqlite3");
        string temporarySnapshot = snapshot + ".new";
        try
        {
            if (!File.Exists(Path.Combine(projectDirectory, "compose.yaml")))
                throw new FileNotFoundException("compose.yaml was not found next to this executable.");

            string backup = "import os,sqlite3; from sqlalchemy.engine import make_url; " +
                "url=make_url(os.environ['DATABASE_URL']); assert url.get_backend_name() == 'sqlite', 'SQLite database required'; " +
                "source=sqlite3.connect('file:' + url.database + '?mode=ro',uri=True); " +
                "target=sqlite3.connect('/tmp/zaban-viewer-copy.sqlite3'); source.backup(target); target.close(); source.close()";
            RunDocker(projectDirectory, "compose exec -T backend python -c \"" + backup + "\"");
            if (File.Exists(temporarySnapshot))
                File.Delete(temporarySnapshot);
            RunDocker(projectDirectory, "compose cp backend:/tmp/zaban-viewer-copy.sqlite3 \"" + temporarySnapshot + "\"");
            if (File.Exists(snapshot))
                File.Replace(temporarySnapshot, snapshot, null);
            else
                File.Move(temporarySnapshot, snapshot);

            Console.WriteLine("SQLite snapshot updated: " + snapshot);
            Console.WriteLine("Refresh the file in VS Code to see the latest data.");
            Console.WriteLine("Press Enter to close this window.");
            Console.ReadLine();
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error.Message);
            Console.Error.WriteLine("Press Enter to close this window.");
            Console.ReadLine();
            return 1;
        }
    }
}
