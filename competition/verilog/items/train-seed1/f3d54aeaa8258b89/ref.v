module cell_41ca3e (
    input clk,
    input rst_n,
    input en,
    output reg [4:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 5'd24;
    else if (en) q <= {q[3:0], q[4]} ^ ({5{q[4]}} & 5'b10000);
  end
endmodule
