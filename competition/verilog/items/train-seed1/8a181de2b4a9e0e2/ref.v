module stage_ea988f (
    input clk,
    input rst_n,
    input en,
    output reg [4:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 5'd5;
    else if (en) q <= {q[3:0], q[4]} ^ ({5{q[4]}} & 5'b01000);
  end
endmodule
