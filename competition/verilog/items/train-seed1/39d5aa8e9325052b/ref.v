module path_16bc2a (
    input clk,
    input rst_n,
    input load,
    input en,
    input [2:0] d,
    output sout
);
  reg [2:0] r;
  always @(posedge clk) begin
    if (!rst_n) r <= 3'd0;
    else if (load) r <= d;
    else if (en) r <= {1'b0, r[2:1]};
  end
  assign sout = r[0];
endmodule
