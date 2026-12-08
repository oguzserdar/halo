module core_9c3fdd (
    input clk,
    input rst_n,
    input en,
    output reg [7:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 8'd137;
    else if (en) q <= {q[6:0], q[7]} ^ ({8{q[7]}} & 8'b00000010);
  end
endmodule
