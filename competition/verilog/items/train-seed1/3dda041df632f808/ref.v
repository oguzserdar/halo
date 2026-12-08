module unit_62b9a3 (
    input clk,
    input rst_n,
    input load,
    input en,
    input [6:0] d,
    output sout
);
  reg [6:0] r;
  always @(posedge clk) begin
    if (!rst_n) r <= 7'd0;
    else if (load) r <= d;
    else if (en) r <= {1'b0, r[6:1]};
  end
  assign sout = r[0];
endmodule
